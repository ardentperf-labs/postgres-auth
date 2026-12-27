// A local Workload API fixture for SPIFFE Helper. Only the helper writes the
// files consumed by clients. Each invocation represents one issuance.
package main

import (
	"context"
	"crypto/rsa"
	"crypto/x509"
	"encoding/pem"
	"errors"
	"log"
	"net"
	"os"
	"os/exec"
	"time"

	"github.com/spiffe/go-spiffe/v2/bundle/jwtbundle"
	pb "github.com/spiffe/go-spiffe/v2/proto/spiffe/workload"
	"github.com/spiffe/go-spiffe/v2/spiffeid"
	"github.com/spiffe/go-spiffe/v2/svid/jwtsvid"
	"google.golang.org/grpc"
)

type fixture struct {
	pb.UnimplementedSpiffeWorkloadAPIServer
	id     spiffeid.ID
	stage  string
	bundle *jwtbundle.Bundle
}

func check(err error) {
	if err != nil {
		log.Fatal(err)
	}
}

func read(path string) []byte {
	data, err := os.ReadFile(path)
	check(err)
	return data
}

func der(path string) []byte {
	block, _ := pem.Decode(read(path))
	if block == nil {
		log.Fatal("invalid PEM in ", path)
	}
	return block.Bytes
}

func (f *fixture) FetchX509SVID(_ *pb.X509SVIDRequest, stream grpc.ServerStreamingServer[pb.X509SVIDResponse]) error {
	return stream.Send(&pb.X509SVIDResponse{Svids: []*pb.X509SVID{{
		SpiffeId: f.id.String(), X509Svid: der(f.stage + ".crt"),
		X509SvidKey: read(f.stage + ".pk8"), Bundle: der("ca.crt"),
	}}})
}

func (f *fixture) FetchJWTBundles(_ *pb.JWTBundlesRequest, stream grpc.ServerStreamingServer[pb.JWTBundlesResponse]) error {
	data, err := f.bundle.Marshal()
	if err != nil {
		return err
	}
	if err := stream.Send(&pb.JWTBundlesResponse{Bundles: map[string][]byte{f.id.TrustDomain().IDString(): data}}); err != nil {
		return err
	}
	<-stream.Context().Done()
	return nil
}

func (f *fixture) FetchJWTSVID(_ context.Context, req *pb.JWTSVIDRequest) (*pb.JWTSVIDResponse, error) {
	token := string(read("issued.jwt"))
	svid, err := jwtsvid.ParseAndValidate(token, f.bundle, req.Audience)
	if err != nil {
		return nil, err
	}
	if svid.ID != f.id {
		return nil, errors.New("unexpected fixture subject")
	}
	return &pb.JWTSVIDResponse{Svids: []*pb.JWTSVID{{SpiffeId: f.id.String(), Svid: token}}}, nil
}

func main() {
	helper, stage, subject := os.Args[1], os.Args[2], os.Args[3]
	id := spiffeid.RequireFromString(subject)
	key, err := x509.ParsePKCS8PrivateKey(der("jwt.key"))
	check(err)
	bundle := jwtbundle.New(id.TrustDomain())
	check(bundle.AddJWTAuthority("test", key.(*rsa.PrivateKey).Public()))
	sock, err := net.Listen("unix", "workload.sock")
	check(err)
	server := grpc.NewServer()
	pb.RegisterSpiffeWorkloadAPIServer(server, &fixture{id: id, stage: stage, bundle: bundle})
	go server.Serve(sock)
	ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, helper, "-daemon-mode=false")
	out, err := cmd.CombinedOutput()
	if err != nil {
		os.Stderr.Write(out)
	}
	server.Stop()
	check(err)
}
