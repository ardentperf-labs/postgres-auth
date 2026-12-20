// Validate the test issuer's JWT-SVID before using it as a SCRAM password.
package main

import (
	"crypto/x509"
	"encoding/pem"
	"github.com/spiffe/go-spiffe/v2/bundle/jwtbundle"
	"github.com/spiffe/go-spiffe/v2/spiffeid"
	"github.com/spiffe/go-spiffe/v2/svid/jwtsvid"
	"io"
	"os"
)

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func main() {
	key, err := os.ReadFile("issuer.pub")
	check(err)
	block, _ := pem.Decode(key)
	pub, err := x509.ParsePKIXPublicKey(block.Bytes)
	check(err)
	bundle := jwtbundle.New(spiffeid.RequireTrustDomainFromString("example.test"))
	check(bundle.AddJWTAuthority("local", pub))
	token, err := io.ReadAll(os.Stdin)
	check(err)
	svid, err := jwtsvid.ParseAndValidate(string(token), bundle, []string{"postgres"})
	check(err)
	if svid.ID.String() != "spiffe://example.test/workload" {
		panic("unexpected subject")
	}
}
