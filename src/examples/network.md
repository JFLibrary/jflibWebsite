## Server and client {#http}

```rust
use netio::{Client, Headers, Request, Response, Server, ServerConfig, Url};

// a client over TLS, checked against the system's certificates
let client = Client::new().with_connector(netio::trust::system_connector(Vec::new()));
let url = Url::parse("https://example.org/")?;
let page = client.get(&url, &Headers::new()).ok()?;

// a server with a worker pool
let addr = SocketAddr::parse("127.0.0.1:8080")?;
let server = Server::start(&addr, ServerConfig::default(), Arc::new(|r: &Request| match r.path() {
    "/health" => Response::text(200, "ok"),
    _ => Response::new(404),
})).ok()?;
```

```rust
use netio::{trust, Client};

// HTTP/3 first, then HTTP/2, then HTTP/1.1: what the server speaks
let mut client = Client::new().with_connector(trust::system_connector_h2(Vec::new()));
client.quic = Some(trust::system_quic(Vec::new()));
```

```rust
use netio::ssh::{Client, HostKeyCheck};

// a command on another machine
let tcp = plat::net::TcpStream::connect(&addr, 5_000)?;
let mut ssh = Client::connect(Box::new(tcp), HostKeyCheck::Pinned("SHA256:...".into()))?;
ssh.auth_key("admin", &key)?;
let result = ssh.exec("uname -a", b"", 1 << 20)?; // status, stdout, stderr
```

## Certificates {#certificates}

```rust
use netio::acme::{self, Acme, Http01, Identifier, NewAccount, OrderOptions};

// Let's Encrypt asks back over port 80, where the server runs http.handler(..)
let client = netio::Client::new().with_connector(netio::trust::system_connector(Vec::new()));
let ca = Acme::new(client, acme::LETS_ENCRYPT)?;
let account = ca.account(account_key, &NewAccount { terms_agreed: true, ..Default::default() })?;
let names = [Identifier::parse("example.org")];
let mut http = Http01::new();
let issued = account.issue(&names, &cert_key, &mut http, &OrderOptions::default())?;
let identity = issued.identity(&cert_key); // for the server's TLS
```

## Cryptography and compression {#crypto}

```rust
// a key from a password, then authenticated encryption
let mut key = [0u8; 32];
crypto::argon2::argon2id(b"correct horse", &salt, &crypto::argon2::Params::KEY, &mut key);
let sealed = crypto::aead::seal(&key, &nonce, b"", b"secret text"); // ChaCha20-Poly1305
let open = crypto::aead::open(&key, &nonce, b"", &sealed); // None: changed or another key

let id = crypto::blake3::hash(&data);

let small = compress::zstd::compress(&data, 3);
let back = compress::zstd::decompress(&small, 1 << 20); // at most 1 MiB
```

## Storage {#storage}

```rust
// JSON collections in a crash-safe journal
let store = datastore::Store::open("data://notes")?;
store.add_index("notes", "tag", datastore::Index::field("tag"))?;
store.put("notes", "1", json::parse(br#"{"title": "Milk", "tag": "shopping"}"#)?)?;
let hits = store.find("notes", "tag", &datastore::Key::Str(String::from("shopping")))?;
```

```rust
// a deduplicating, encrypted repository
let repo = cas::Repo::open("data://backup", cas::Unlock::Passphrase(pass))?;
let mut w = repo.writer();
let id = w.put(cas::KIND_DATA, &data)?; // the same data is stored once
let stats = w.finish()?;
```

## Files on servers {#remote-files}

```rust
use netfs::{s3, sigv4::Credentials, dav};

// Amazon S3, or a service with its API
let creds = Credentials::new(&access_key, &secret_key);
let cfg = s3::Config::aws("eu-central-1", "my-backups", creds)?;
let bucket = s3::Bucket::new(cfg, client);
bucket.put("reports/2026-12.pdf", &pdf)?;
for o in bucket.list("reports/", Some("/"))?.objects {
    self.files.push((o.key, o.size));
}

// WebDAV: a Nextcloud, a NAS
let cfg = dav::Config::new("https://cloud.example.org/remote.php/dav/files/anna/", "anna", &password)?;
let dav = dav::Dav::new(cfg, dav_client);
dav.put("Backups/notes.txt", b"...")?;
```

## Local network {#local-network}

```rust
use netio::mdns;

// PERMISSIONS has the line net.mdns query
for p in mdns::browse("_ipp._tcp", 1500)? { // printers, for 1.5 s
    self.printers.push((p.instance, p.host, p.port));
}
let nas = mdns::resolve("nas.local", 1000)?; // the addresses of a name
```

## Packets {#packets}

```rust
// a UDP packet from the inside out
let mut p = Pkt::new(netpkt::pkt::HEADROOM, b"payload");
UdpHdr::new(40000, 53).push_v4(&mut p, src, dst);
Ipv4Hdr::new(src, dst, ipv4::PROTO_UDP, 64).push_onto(&mut p);
EthHdr { dst: gateway, src: mac, ethertype: eth::ET_IPV4 }.push_onto(&mut p);
let frame = p.into_vec();

// what Wireshark opens
let mut out = pcapng::Writer::new("My simulator");
let nic = out.add_interface("eth0", pcapng::LINKTYPE_ETHERNET, 0);
out.packet(nic, time_ns, &frame);
plat::write_file("documents://run.pcapng", &out.finish());
```
