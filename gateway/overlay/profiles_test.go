package app

import (
	"fmt"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestExplicitAccounts(t *testing.T) {
	old := cfg
	defer func() { cfg = old }()
	t.Setenv("BRIDGE_DESKTOP", "2")
	dir := t.TempDir()
	cfg.DBPath = filepath.Join(dir, "data", "test.db")
	r := httptest.NewRequest("GET", "/v1/local/account", nil)
	if requestedProfile(r) != -1 || approvedHash(0) != "" {
		t.Fatal("empty selection allowed")
	}
	file := filepath.Join(dir, "profiles.json")
	body := `{"version":2,"accounts":[{"slot":4,"hash":"` + strings.Repeat("a", 64) + `"},{"slot":1,"hash":"` + strings.Repeat("b", 64) + `"},{"slot":7,"hash":"` + strings.Repeat("c", 64) + `"}]}`
	if err := os.WriteFile(file, []byte(body), 0600); err != nil {
		t.Fatal(err)
	}
	for _, n := range []int{4, 1, 7, 0, 5, 9} {
		r.Header.Set("X-Personal-Account", fmt.Sprintf("slot-%d", n))
		if (requestedProfile(r) == n) != (n == 4 || n == 1 || n == 7) {
			t.Fatal(n)
		}
	}
	os.WriteFile(file, []byte(strings.Replace(body, `"slot":4`, `"slot":1`, 1)), 0600)
	if approvedHash(1) != "" {
		t.Fatal("ambiguous selection accepted")
	}
}
