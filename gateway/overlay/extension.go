package app

import (
	"crypto/subtle"
	"fmt"
	"net"
	"net/http"
	"os"
	"regexp"
	"strings"
	"sync/atomic"
	"time"
)

// A local pairing can use a single upstream operation. It cannot sign into
// the admin console, read session data or send prompts.
var extensionOrigin = regexp.MustCompile(`^chrome-extension://[a-p]{32}$`)
var latestExtensionUpdate atomic.Int64

func extensionEnabled() bool {
	key := os.Getenv("BRIDGE_PAIRING_KEY")
	return len(key) == 64 && key != cfg.AdminToken && key != os.Getenv("API_KEY")
}

func extensionAuthorized(r *http.Request) bool {
	host, _, _ := net.SplitHostPort(r.RemoteAddr)
	origin := r.Header.Get("Origin")
	if !extensionEnabled() || !net.ParseIP(host).IsLoopback() ||
		r.Host != fmt.Sprintf("127.0.0.1:%d", cfg.Port) || r.URL.RawQuery != "" ||
		(origin != "" && !extensionOrigin.MatchString(origin)) {
		return false
	}
	return subtle.ConstantTimeCompare([]byte(r.Header.Get("Authorization")), []byte("Bearer "+os.Getenv("BRIDGE_PAIRING_KEY"))) == 1
}

func extensionCheck(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	if r.Method != http.MethodGet || !extensionAuthorized(r) {
		http.Error(w, "Pairing unavailable", http.StatusForbidden)
		return
	}
	w.WriteHeader(http.StatusNoContent)
}

type pairingResponse struct {
	http.ResponseWriter
	status int
}

func (p *pairingResponse) WriteHeader(code int) { p.status = code; p.ResponseWriter.WriteHeader(code) }

func extensionAccess(next http.HandlerFunc) http.HandlerFunc {
	legacy := requireAuth(next)
	return func(w http.ResponseWriter, r *http.Request) {
		if !extensionAuthorized(r) {
			legacy(w, r)
			return
		}
		if r.Method != "POST" || r.URL.Path != "/admin/api/cookies/sync" ||
			strings.Split(r.Header.Get("Content-Type"), ";")[0] != "application/json" {
			http.Error(w, "Forbidden", http.StatusForbidden)
			return
		}
		reply := &pairingResponse{ResponseWriter: w, status: 200}
		next(reply, r)
		if reply.status == 200 {
			latestExtensionUpdate.Store(time.Now().Unix())
		}
	}
}
