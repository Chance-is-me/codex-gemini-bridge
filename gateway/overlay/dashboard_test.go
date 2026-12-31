package app

import (
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestLocalViewBoundaries(t *testing.T) {
	saved := cfg
	defer func() {
		cfg = saved
		dash.cacheFile = ""
		dash.modeFile = ""
		dash.nonce = ""
		dash.usage = [2]displayRow{}
	}()
	d := t.TempDir()
	cfg.DBPath = filepath.Join(d, "data", "test.db")
	cfg.Port = 18083
	cfg.SecondarySlot = 5
	cfg.SecondaryHash = "fixture"
	os.Mkdir(filepath.Join(d, "data"), 0700)
	file := filepath.Join(d, "account-mode")
	os.WriteFile(file, []byte("auto\n"), 0600)
	m := http.NewServeMux()
	mountDashboard(m)
	const base = "http://127.0.0.1:18083"
	q := func(method, path, origin, key, body, addr string) int {
		r := httptest.NewRequest(method, base+path, strings.NewReader(body))
		r.RemoteAddr = addr
		r.Header.Set("Content-Type", "application/json")
		r.Header.Set("Origin", origin)
		r.Header.Set("X-Local-View", key)
		w := httptest.NewRecorder()
		m.ServeHTTP(w, r)
		if w.Header().Get("Access-Control-Allow-Origin") != "" {
			t.Fatal("unexpected CORS")
		}
		return w.Code
	}
	const addr = "127.0.0.1:1234"
	body := `{"mode":"secondary","was":"auto"}`
	for i, k := range [][4]string{{"https://example.invalid", dash.nonce, body, addr}, {base, "", body, addr}, {base, dash.nonce, body, "192.0.2.123:1"}} {
		if q("POST", "/status/mode", k[0], k[1], k[2], k[3]) != 403 {
			t.Fatal(i)
		}
	}
	if q("POST", "/status/mode", base, dash.nonce, `{"mode":"other","was":"auto"}`, addr) != 400 {
		t.Fatal("invalid mode accepted")
	}
	if dashMode() != "auto" {
		t.Fatal("unexpected mutation")
	}
	if q("POST", "/status/mode", base, dash.nonce, body, addr) != 200 || dashMode() != "secondary" {
		t.Fatal("write")
	}
	if q("POST", "/status/mode", base, dash.nonce, body, addr) != 409 {
		t.Fatal("stale write")
	}
	if q("GET", "/status/state", "", dash.nonce, "", addr) != 200 {
		t.Fatal("read")
	}
	if q("GET", "/status", "", "", "", addr) != 200 {
		t.Fatal("page")
	}
	u, v := 42.0, 0.42
	s := quotaBucket{Window: "5h", UsedPercent: &u, UsedRatio: &v}
	w := s
	w.Window = "weekly"
	rememberQuota(0, accountQuotaView{Tier: 2, Label: "NEVER_DISPLAY", Buckets: []quotaBucket{s, w}})
	rememberQuota(0, accountQuotaView{Error: "NEVER_DISPLAY"})
	st := snapshot()
	if !st.Usage[0].Failed || st.Usage[0].Short.Used != 42 || st.Usage[0].At < time.Now().Unix()-2 {
		t.Fatal(fmt.Sprint(st))
	}
	rememberQuota(5, accountQuotaView{Tier: 2, Buckets: []quotaBucket{s, w}})
	if len(snapshot().Usage) != 2 || snapshot().Usage[1].At == 0 {
		t.Fatal("secondary slot was not mapped")
	}
	cfg.SecondarySlot = 0
	cfg.SecondaryHash = ""
	if len(snapshot().Usage) != 1 || validMode("auto") || !validMode("primary") {
		t.Fatal("single account exposed a backup")
	}
	if q("POST", "/status/mode", base, dash.nonce, body, addr) != 403 {
		t.Fatal("single-account mode changed")
	}
	r := httptest.NewRequest("GET", base+"/status", nil)
	r.RemoteAddr = addr
	r.Host = "foreign.invalid"
	res := httptest.NewRecorder()
	m.ServeHTTP(res, r)
	if res.Code != 403 {
		t.Fatal("untrusted host accepted")
	}
	cache, _ := os.ReadFile(dash.cacheFile)
	if strings.Contains(string(cache), "NEVER_DISPLAY") {
		t.Fatal("cache leak")
	}
}
