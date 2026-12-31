package app

import (
	"bytes"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

// The profiles file is an allowlist, never an instruction to probe unknown slots.
type chosenAccount struct {
	Slot int    `json:"slot"`
	Hash string `json:"hash"`
}
type choices struct {
	Version  int             `json:"version"`
	Accounts []chosenAccount `json:"accounts"`
}

func desktopMode() bool { return os.Getenv("BRIDGE_DESKTOP") == "2" }
func chosen() []chosenAccount {
	if !desktopMode() {
		return nil
	}
	data, err := os.ReadFile(filepath.Join(filepath.Dir(filepath.Dir(cfg.DBPath)), "profiles.json"))
	var x choices
	if err != nil || len(data) > 65536 || json.Unmarshal(data, &x) != nil || x.Version != 2 {
		return nil
	}
	seen := map[int]bool{}
	ids := map[string]bool{}
	for _, a := range x.Accounts {
		raw, err := hex.DecodeString(a.Hash)
		if err != nil || len(raw) != 32 || a.Slot < 0 || a.Slot > 9999 || seen[a.Slot] || ids[a.Hash] || strings.ToLower(a.Hash) != a.Hash {
			return nil
		}
		seen[a.Slot] = true
		ids[a.Hash] = true
	}
	return x.Accounts
}
func selectedHash(slot int) string {
	for _, a := range chosen() {
		if a.Slot == slot {
			return a.Hash
		}
	}
	return ""
}
func profileHeader(r *http.Request) int {
	s := r.Header.Get("X-Personal-Account")
	if !strings.HasPrefix(s, "slot-") {
		return -1
	}
	n, err := strconv.Atoi(strings.TrimPrefix(s, "slot-"))
	if err != nil || s != fmt.Sprintf("slot-%d", n) || selectedHash(n) == "" {
		return -1
	}
	return n
}

// The UI process has a private loopback port. Forward only its named methods,
// no admin cookies, no browser session data and no caller supplied routing.
func mountDesktop(mux *http.ServeMux) {
	mux.HandleFunc("/status", desktopRequest)
	mux.HandleFunc("/v1/local/preference", requireAPIKey(desktopPreference))
	mux.HandleFunc("/status/", desktopRequest)
	mux.HandleFunc("/v1/local/setup/", desktopRequest)
}
func desktopRequest(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	w.Header().Set("X-Content-Type-Options", "nosniff")
	w.Header().Set("Referrer-Policy", "no-referrer")
	w.Header().Set("X-Frame-Options", "DENY")
	w.Header().Set("Cross-Origin-Resource-Policy", "same-origin")
	fail := func() { http.Error(w, "Forbidden", 403) }
	host := fmt.Sprintf("127.0.0.1:%d", cfg.Port)
	ip, _, _ := net.SplitHostPort(r.RemoteAddr)
	if r.Host != host || !net.ParseIP(ip).IsLoopback() || r.URL.RawQuery != "" || r.URL.RawPath != "" {
		fail()
		return
	}
	origin := r.Header.Get("Origin")
	path := r.URL.Path
	ext := strings.HasPrefix(path, "/v1/local/setup/")
	if ext {
		if !extensionOrigin.MatchString(origin) || r.Method != "POST" {
			fail()
			return
		}
		if path != "/v1/local/setup/pair" && !extensionAuthorized(r) {
			fail()
			return
		}
	} else if r.Method == "POST" {
		if origin != "http://"+host {
			fail()
			return
		}
	} else if r.Method != "GET" || path != "/status" || (origin != "" && origin != "http://"+host) {
		fail()
		return
	}
	if r.Method == "POST" && r.Header.Get("Content-Type") != "application/json" {
		fail()
		return
	}
	port, err := strconv.Atoi(os.Getenv("BRIDGE_UI_PORT"))
	secret := os.Getenv("BRIDGE_UI_SECRET")
	if err != nil || port < 1024 || port > 65535 || len(secret) != 64 {
		fail()
		return
	}
	body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 24576))
	if err != nil {
		fail()
		return
	}
	u := "http://127.0.0.1:" + strconv.Itoa(port) + path
	req, err := http.NewRequestWithContext(r.Context(), r.Method, u, bytes.NewReader(body))
	if err != nil {
		fail()
		return
	}
	req.Header.Set("X-Service", secret)
	if ext {
		req.Header.Set("X-Extension-Origin", origin)
	} else {
		req.Header.Set("X-Dashboard", r.Header.Get("X-Dashboard"))
	}
	req.Header.Set("X-Last-Sync", strconv.FormatInt(latestExtensionUpdate.Load(), 10))
	client := http.Client{Timeout: 25 * time.Second, Transport: &http.Transport{DisableKeepAlives: true}, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}
	resp, err := client.Do(req)
	if err != nil {
		http.Error(w, "Local service unavailable", 503)
		return
	}
	defer resp.Body.Close()
	for _, field := range []string{"Content-Type", "Content-Security-Policy"} {
		if v := resp.Header.Get(field); v != "" {
			w.Header().Set(field, v)
		}
	}
	w.WriteHeader(resp.StatusCode)
	_, _ = io.Copy(w, io.LimitReader(resp.Body, 512<<10))
}

func desktopPreference(w http.ResponseWriter, r *http.Request) {
	if r.Method != "POST" || !desktopMode() {
		http.NotFound(w, r)
		return
	}
	r.URL.Path = "/status/choose"
	r.Header.Set("Origin", "http://"+r.Host)
	r.Header.Set("X-Dashboard", os.Getenv("BRIDGE_UI_SECRET"))
	desktopRequest(w, r)
}
