package app

import (
	"crypto/rand"
	"crypto/subtle"
	_ "embed"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"
)

//go:embed dashboard.html
var dashboardHTML string

// Display-only snapshots. Model routing still checks the current identity and
// quota in the existing request path. Never cache addresses, prompts or errors.
type displayWindow struct {
	Used  float64 `json:"used"`
	Reset int64   `json:"reset"`
}
type displayRow struct {
	At     int64         `json:"at"`
	Failed bool          `json:"failed"`
	Empty  bool          `json:"empty"`
	Paid   bool          `json:"paid"`
	Short  displayWindow `json:"short"`
	Week   displayWindow `json:"week"`
}
type displayState struct {
	Extension bool         `json:"extension"`
	Synced    int64        `json:"synced"`
	Mode      string       `json:"mode"`
	Usage     []displayRow `json:"usage"`
	Pending   bool         `json:"pending"`
	Now       int64        `json:"now"`
}

var dash struct {
	sync.Mutex
	usage     [2]displayRow
	running   bool
	started   time.Time
	nonce     string
	modeFile  string
	cacheFile string
}

func dualView() bool {
	return cfg.SecondarySlot > 0 && cfg.SecondaryHash != ""
}

func validMode(m string) bool {
	if !dualView() {
		return m == "primary"
	}
	switch m {
	case "auto", "auto_secondary", "primary", "secondary":
		return true
	}
	return false
}

func dashMode() string {
	raw, err := os.ReadFile(dash.modeFile)
	mode := strings.TrimSpace(string(raw))
	if err != nil || !validMode(mode) {
		return ""
	}
	return mode
}

func atomicDashboardFile(name string, b []byte) error {
	f, err := os.CreateTemp(filepath.Dir(name), ".web-state-*")
	if err != nil {
		return err
	}
	defer os.Remove(f.Name())
	_, err = f.Write(b)
	if e := f.Close(); err == nil {
		err = e
	}
	if err != nil {
		return err
	}
	return os.Rename(f.Name(), name)
}

func asDisplayRow(q accountQuotaView, now int64) (displayRow, bool) {
	row := displayRow{At: now, Paid: q.Tier > 1}
	if q.Error != "" || q.Tier < 1 {
		return row, false
	}
	var found int
	for _, b := range q.Buckets {
		if b.Window != "5h" && b.Window != "weekly" {
			continue
		}
		if b.UsedRatio == nil || b.UsedPercent == nil || *b.UsedPercent < 0 || *b.UsedPercent > 100 {
			return row, false
		}
		x := displayWindow{Used: *b.UsedPercent, Reset: b.ResetsAt}
		if b.Window == "5h" {
			if found&1 != 0 {
				return row, false
			}
			row.Short = x
			found |= 1
		} else {
			if found&2 != 0 {
				return row, false
			}
			row.Week = x
			found |= 2
		}
		row.Empty = row.Empty || *b.UsedRatio >= 1 || (b.Remaining <= 0 && b.Capacity != nil && *b.Capacity > 0)
	}
	return row, found == 3
}

func rememberQuota(slot int, q accountQuotaView) {
	if slot != 0 && (!dualView() || slot != cfg.SecondarySlot) {
		return
	}
	dash.Lock()
	defer dash.Unlock()
	if dash.cacheFile == "" {
		return
	}
	idx := 0
	if slot != 0 {
		idx = 1
	}
	row, ok := asDisplayRow(q, time.Now().Unix())
	if ok {
		dash.usage[idx] = row
	} else {
		dash.usage[idx].Failed = true
	}
	if b, err := json.Marshal(visibleRows()); err == nil {
		_ = atomicDashboardFile(dash.cacheFile, b)
	}
}

// Caller must hold dash.Lock. Copy rows before marshalling outside the lock.
func visibleRows() []displayRow {
	count := 1
	if dualView() {
		count = 2
	}
	return append([]displayRow(nil), dash.usage[:count]...)
}

func snapshot() displayState {
	dash.Lock()
	defer dash.Unlock()
	return displayState{Extension: extensionEnabled(), Synced: latestExtensionUpdate.Load(), Mode: dashMode(), Usage: visibleRows(), Pending: dash.running, Now: time.Now().Unix()}
}

func startDisplayRefresh() {
	dash.Lock()
	if dash.running || time.Since(dash.started) < 8*time.Second {
		dash.Unlock()
		return
	}
	dash.running = true
	dash.started = time.Now()
	dash.Unlock()
	go func() {
		defer func() { dash.Lock(); dash.running = false; dash.Unlock() }()
		// Always leave one upstream connection for a real collaboration.
		slots := []int{0}
		if dualView() {
			slots = append(slots, cfg.SecondarySlot)
		}
		for _, slot := range slots {
			accounts := accountList()
			if !safeBridgeRuntime() || len(accounts) != 1 || !localProfile(&accounts[0], slot) {
				rememberQuota(slot, accountQuotaView{})
				continue
			}
			a := accounts[0]
			invalidateXSRF(a.Cookie)
			rememberQuota(slot, quotaFor(a, time.Now()))
		}
	}()
}

func mountDashboard(mux *http.ServeMux) {
	if desktopMode() {
		mountDesktop(mux)
		return
	}
	dash.usage = [2]displayRow{}
	b := make([]byte, 24)
	if _, err := rand.Read(b); err != nil {
		panic("dashboard nonce unavailable")
	}
	dash.nonce = hex.EncodeToString(b)
	dataDir := filepath.Dir(cfg.DBPath)
	dash.modeFile = filepath.Join(filepath.Dir(dataDir), "account-mode")
	dash.cacheFile = filepath.Join(dataDir, "usage-view.json")
	if raw, err := os.ReadFile(dash.cacheFile); err == nil {
		var rows [2]displayRow
		if json.Unmarshal(raw, &rows) == nil {
			dash.usage = rows
		}
	}
	for _, path := range []string{"/status", "/status/state", "/status/refresh", "/status/mode"} {
		mux.HandleFunc(path, dashboard)
	}
}

func dashboard(w http.ResponseWriter, r *http.Request) {
	host := fmt.Sprintf("127.0.0.1:%d", cfg.Port)
	ip, _, _ := net.SplitHostPort(r.RemoteAddr)
	origin := r.Header.Get("Origin")
	site := r.Header.Get("Sec-Fetch-Site")
	page := r.URL.Path == "/status"
	deny := func() { http.Error(w, "Forbidden", http.StatusForbidden) }
	h := w.Header()
	h.Set("Cache-Control", "no-store")
	h.Set("X-Content-Type-Options", "nosniff")
	h.Set("Referrer-Policy", "no-referrer")
	h.Set("Cross-Origin-Resource-Policy", "same-origin")
	h.Set("Cross-Origin-Opener-Policy", "same-origin")
	h.Set("X-Frame-Options", "DENY")
	if page {
		h.Set("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'; script-src 'nonce-"+dash.nonce+"'; style-src 'unsafe-inline'; connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'")
	}
	if !net.ParseIP(ip).IsLoopback() || r.Host != host || (origin != "" && origin != "http://"+host) || r.URL.RawQuery != "" {
		deny()
		return
	}
	if page {
		if r.Method != "GET" {
			deny()
			return
		}
		if dest := r.Header.Get("Sec-Fetch-Dest"); dest != "" && dest != "document" {
			deny()
			return
		}
		h.Set("Content-Type", "text/html; charset=utf-8")
		initial, _ := json.Marshal(snapshot())
		io.WriteString(w, strings.NewReplacer("__DASH__", dash.nonce, "__INITIAL__", string(initial)).Replace(dashboardHTML))
		return
	}
	if dash.nonce == "" || (site != "" && site != "same-origin") || subtle.ConstantTimeCompare([]byte(r.Header.Get("X-Local-View")), []byte(dash.nonce)) != 1 {
		deny()
		return
	}
	if r.Method == "POST" && origin == "http://"+host && r.Header.Get("Content-Type") == "application/json" {
		switch r.URL.Path {
		case "/status/refresh":
			startDisplayRefresh()
		case "/status/mode":
			if !dualView() {
				deny()
				return
			}
			var p struct {
				Mode string `json:"mode"`
				Was  string `json:"was"`
			}
			b, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 128))
			if err != nil || json.Unmarshal(b, &p) != nil || !validMode(p.Mode) {
				http.Error(w, "Invalid mode", 400)
				return
			}
			dash.Lock()
			if p.Was != dashMode() {
				dash.Unlock()
				http.Error(w, "Preference changed", 409)
				return
			}
			err = atomicDashboardFile(dash.modeFile, []byte(p.Mode+"\n"))
			dash.Unlock()
			if err != nil {
				http.Error(w, "Cannot save", 500)
				return
			}
		default:
			deny()
			return
		}
	} else if r.Method != "GET" || r.URL.Path != "/status/state" {
		deny()
		return
	}
	h.Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(snapshot())
}
