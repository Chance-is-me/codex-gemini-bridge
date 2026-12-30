package app

import (
	"crypto/sha256"
	"fmt"
	"net/http/httptest"
	"testing"
)

func TestPersonalGuard(t *testing.T) {
	id := fmt.Sprintf("%x", sha256.Sum256([]byte("test@example.invalid")))
	one := []byte(`{"oPEP7c":"Test@example.invalid"}`)
	if !activeAccountMatches(one, 0, id) {
		t.Fatal("matching account not accepted")
	}
	for _, bad := range [][]byte{nil, []byte(`{"addr":"test@example.invalid"}`), []byte(`{"oPEP7c":"wrong@example.invalid"}`), append(one, one...)} {
		if activeAccountMatches(bad, 0, id) {
			t.Fatal("wrong or ambiguous account accepted")
		}
	}
	if activeAccountMatches(one, 1, id) || activeAccountMatches(one, 0, "") {
		t.Fatal("wrong slot or empty identity")
	}
}

func TestPersonalRoutes(t *testing.T) {
	for _, m := range []string{"Neon", "Hydrogen", "Carbon"} {
		mc := ModelConfig{Upstream: "4 " + m}
		for _, incoming := range []string{"Neon", "Hydrogen", "Carbon", "3.5 Flash-Lite", "Neon Lite", "Other"} {
			if modelDowngraded(mc, incoming) != (incoming != m) {
				t.Fatalf("%s vs %s", m, incoming)
			}
		}
	}
}

func TestPersonalSlots(t *testing.T) {
	old := cfg
	cfg.SecondarySlot = 2
	defer func() { cfg = old }()
	cfg.PrimaryHash = fmt.Sprintf("%x", sha256.Sum256([]byte("first@example.test")))
	cfg.SecondaryHash = fmt.Sprintf("%x", sha256.Sum256([]byte("second@example.test")))
	for _, slot := range []int{-1, 0, 1, 2, 3, 4} {
		a := CookieAccount{AuthUser: 0, Label: "Primary", Status: "enabled"}
		ok := localProfile(&a, slot)
		if ok != (slot == 0 || slot == 2) {
			t.Fatal(slot)
		}
		if ok && a.AuthUser != slot {
			t.Fatal("wrong slot")
		}
		if activeAccountMatches([]byte(`{"oPEP7c":"second@example.test"}`), slot, approvedHash(slot)) != (slot == 2) {
			t.Fatal("account mismatch")
		}
	}
	wrong := CookieAccount{AuthUser: 1, Label: "Primary", Status: "enabled"}
	if localProfile(&wrong, 0) {
		t.Fatal("foreign profile accepted")
	}
}

func TestPersonalNeonHigh(t *testing.T) {
	old := cfg.PersonalOnly
	cfg.PersonalOnly = true
	defer func() { cfg.PersonalOnly = old }()
	mc := Models["gemini-4-neon-thinking"]
	if mc.thinkWire() != thinkingExtended || mc.HexID != hexNeon4 {
		t.Fatal("wrong thinking route")
	}
	for _, v := range []string{"Neon High", "4 Neon High", "Neon", "4 Neon", "Neon Medium", "Helium High", "Neon High Lite", "3.1 Pro High", ""} {
		want := v == "Neon High" || v == "4 Neon High"
		if modelDowngraded(mc, v) == want {
			t.Errorf("unexpected tier decision %q", v)
		}
	}
}

func TestBridgeBindings(t *testing.T) {
	old := cfg
	defer func() { cfg = old }()
	t.Setenv("API_KEY", fmt.Sprintf("%064d", 1))
	cfg = defaultConfig()
	cfg.AdminToken = fmt.Sprintf("%064d", 2)
	cfg.Host = "127.0.0.1"
	cfg.PersonalOnly = true
	cfg.StrictModel = true
	cfg.TemporaryChat = true
	cfg.LogRequests = false
	cfg.DefaultModel = "gemini-4-neon-thinking"
	cfg.PrimaryHash = fmt.Sprintf("%x", sha256.Sum256([]byte("primary@example.invalid")))
	if !safeBridgeConfig(cfg) {
		t.Fatal("single account config")
	}
	r := httptest.NewRequest("GET", "/v1/local/account", nil)
	r.Header.Set("X-Personal-Account", "secondary")
	if requestedProfile(r) != -1 {
		t.Fatal("unbound secondary")
	}
	cfg.SecondarySlot = 5
	if safeBridgeConfig(cfg) {
		t.Fatal("missing secondary identity")
	}
	cfg.SecondaryHash = cfg.PrimaryHash
	if safeBridgeConfig(cfg) {
		t.Fatal("duplicate identity")
	}
	cfg.SecondaryHash = fmt.Sprintf("%x", sha256.Sum256([]byte("secondary@example.invalid")))
	if !safeBridgeConfig(cfg) || requestedProfile(r) != 5 {
		t.Fatal("dual account config")
	}
	cfg.Host = "0.0.0.0"
	if safeBridgeConfig(cfg) {
		t.Fatal("unsafe listener")
	}
}
