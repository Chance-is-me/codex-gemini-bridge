package app

import (
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"net/http"
	"os"
	"regexp"
	"strings"
	"time"
)

// Check the active account in Gemini's existing bootstrap response. Never
// persist or report the page, identity, or session. Reject ambiguous results.
var activeAccountRE = regexp.MustCompile(`"oPEP7c"\s*:\s*"([^"\\]{3,254})"`)
var errUnconfirmedAccount = errors.New("personal Gemini account not verified")

func activeAccountMatches(page []byte, slot int, expected string) bool {
	if (!desktopMode() && slot != 0 && slot != cfg.SecondarySlot) || expected == "" {
		return false
	}
	found := activeAccountRE.FindAllSubmatch(page, 2)
	if len(found) != 1 {
		return false
	}
	value := strings.ToLower(strings.TrimSpace(string(found[0][1])))
	digest := sha256.Sum256([]byte(value))
	return hex.EncodeToString(digest[:]) == expected
}

func safeBridgeConfig(x Config) bool {
	valid := func(s string) bool {
		raw, err := hex.DecodeString(s)
		return err == nil && len(raw) == sha256.Size && strings.ToLower(s) == s
	}
	secondaryOK := x.SecondarySlot == 0 && x.SecondaryHash == "" ||
		x.SecondarySlot >= 1 && x.SecondarySlot <= maxAuthUser &&
			valid(x.SecondaryHash) && x.SecondaryHash != x.PrimaryHash
	return x.PersonalOnly && ((valid(x.PrimaryHash) && secondaryOK) || (desktopMode() && len(os.Getenv("BRIDGE_UI_SECRET")) == 64)) &&
		x.Host == "127.0.0.1" && x.Port > 1023 && x.Port < 65536 &&
		len(x.AdminToken) >= 32 && len(os.Getenv("API_KEY")) >= 32 &&
		x.DefaultModel == "gemini-4-neon-thinking" && x.StrictModel &&
		!x.FallbackAnon && !x.AnonFirst && x.TemporaryChat && !x.MultiTurn &&
		!x.WebChannel && !x.LogRequests
}

func safeBridgeRuntime() bool {
	r := rtCfg()
	return r.StrictModel && !r.FallbackAnon && !r.AnonFirst && r.TemporaryChat &&
		!r.MultiTurn && !r.WebChannel && !r.LogRequests && r.DefaultModel == "gemini-4-neon-thinking"
}

func approvedHash(slot int) string {
	if desktopMode() {
		return selectedHash(slot)
	}
	if slot == 0 {
		return cfg.PrimaryHash
	}
	if slot > 0 && slot == cfg.SecondarySlot {
		return cfg.SecondaryHash
	}
	return ""
}

// One session in the gateway. Only verified slots may receive a prompt.
func localProfile(a *CookieAccount, slot int) bool {
	if a == nil || a.AuthUser != 0 || a.Status != "enabled" || approvedHash(slot) == "" {
		return false
	}
	a.AuthUser = slot
	if desktopMode() {
		a.Label = fmt.Sprintf("Account %d", slot)
		return true
	}
	a.Label = "Primary"
	if slot != 0 {
		a.Label = "Secondary"
	}
	return true
}

func requestedProfile(r *http.Request) int {
	if desktopMode() {
		return profileHeader(r)
	}
	switch r.Header.Get("X-Personal-Account") {
	case "", "primary":
		return 0
	case "secondary":
		if cfg.SecondarySlot > 0 && cfg.SecondaryHash != "" {
			return cfg.SecondarySlot
		}
	}
	return -1
}

func localQuota(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	unavailable := func() { writeJSON(w, 200, map[string]any{"verified": false}) }
	if r.Method != "GET" {
		w.WriteHeader(405)
		return
	}
	slot := requestedProfile(r)
	list := accountList()
	if !safeBridgeRuntime() || len(list) != 1 || !localProfile(&list[0], slot) {
		unavailable()
		return
	}
	a := list[0]
	invalidateXSRF(a.Cookie)
	q := quotaFor(a, time.Now())
	if !desktopMode() {
		rememberQuota(slot, q)
	}
	if desktopMode() && strings.Contains(q.Error, errUnconfirmedAccount.Error()) {
		writeJSON(w, 200, map[string]any{"verified": false, "reason": "identity"})
		return
	}
	if q.Error != "" || q.Tier < 1 {
		unavailable()
		return
	}
	windows := []map[string]any{}
	empty := false
	for _, b := range q.Buckets {
		if b.Window != "5h" && b.Window != "weekly" {
			continue
		}
		if b.UsedRatio == nil || b.UsedPercent == nil {
			continue
		}
		full := *b.UsedRatio >= 1 || (b.Remaining <= 0 && b.Capacity != nil && *b.Capacity > 0)
		empty = empty || full
		windows = append(windows, map[string]any{"window": b.Window, "used": b.UsedPercent, "reset": b.ResetsAt, "exhausted": full})
	}
	writeJSON(w, 200, map[string]any{"verified": true, "name": a.Label, "paid": q.Tier > 1, "windows": windows, "exhausted": empty})
}

// This authenticated capability check is local only. Never return row data.
func localStatus(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	if r.Method != "GET" {
		w.WriteHeader(405)
		return
	}
	profiles := accountList()
	if desktopMode() {
		a := chosen()
		usable := len(profiles) == 1 && profiles[0].Status == "enabled" && profiles[0].AuthUser == 0 && safeBridgeRuntime()
		writeJSON(w, 200, map[string]any{"bridge": 2, "configured": usable && len(a) > 0, "session": usable, "secondary": len(a) > 1, "synced": latestExtensionUpdate.Load()})
		return
	}
	valid := len(profiles) == 1 && localProfile(&profiles[0], 0) && safeBridgeRuntime()
	writeJSON(w, 200, map[string]any{"bridge": 1, "configured": valid, "secondary": cfg.SecondarySlot > 0})
}
