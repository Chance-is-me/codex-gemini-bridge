package app

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestPairingScope(t *testing.T) {
	previous := cfg
	defer func() { cfg = previous; latestExtensionUpdate.Store(0) }()
	cfg.Port = 18083
	cfg.AdminToken = strings.Repeat("a", 64)
	key := strings.Repeat("b", 64)
	t.Setenv("BRIDGE_PAIRING_KEY", key)
	r := httptest.NewRequest("GET", "http://127.0.0.1:18083/v1/local/extension", nil)
	r.RemoteAddr = "127.0.0.1:37645"
	r.Header.Set("Origin", "chrome-extension://"+strings.Repeat("a", 32))
	r.Header.Set("Authorization", "Bearer "+key)
	w := httptest.NewRecorder()
	extensionCheck(w, r)
	if w.Code != 204 || authOK(r) {
		t.Fatal("pairing must be valid but separate from admin")
	}
	r.Header.Set("Content-Type", "application/json")
	r.Method = "POST"
	handler := extensionAccess(func(w http.ResponseWriter, r *http.Request) { w.WriteHeader(200) })
	w = httptest.NewRecorder()
	handler(w, r)
	if w.Code != 403 {
		t.Fatal("wrong operation accepted")
	}
	r.URL.Path = "/admin/api/cookies/sync"
	w = httptest.NewRecorder()
	handler(w, r)
	if w.Code != 200 || latestExtensionUpdate.Load() == 0 {
		t.Fatal("allowed operation failed")
	}
	for _, s := range []string{"https://example.invalid", "http://127.0.0.1:18083", "null"} {
		r.Header.Set("Origin", s)
		if extensionAuthorized(r) {
			t.Fatal("foreign origin")
		}
	}
	r.Header.Del("Origin")
	r.Host = "example.invalid"
	if extensionAuthorized(r) {
		t.Fatal("foreign host")
	}
	r.Host = "127.0.0.1:18083"
	r.RemoteAddr = "192.0.2.1:3000"
	if extensionAuthorized(r) {
		t.Fatal("remote address")
	}
	r.RemoteAddr = "127.0.0.1:3000"
	t.Setenv("BRIDGE_PAIRING_KEY", "")
	if extensionAuthorized(r) {
		t.Fatal("no pairing")
	}
}
