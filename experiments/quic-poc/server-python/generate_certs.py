from datetime import datetime, timedelta
from pathlib import Path
import ipaddress

from cryptography import x509
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

out = Path("certs")
out.mkdir(exist_ok=True)

# Development CA
ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

ca_name = x509.Name([
    x509.NameAttribute(NameOID.COMMON_NAME, "Smash QUIC Development CA")
])

now = datetime.utcnow()

ca_cert = (
    x509.CertificateBuilder()
    .subject_name(ca_name)
    .issuer_name(ca_name)
    .public_key(ca_key.public_key())
    .serial_number(x509.random_serial_number())
    .not_valid_before(now - timedelta(minutes=5))
    .not_valid_after(now + timedelta(days=365))
    .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
    .add_extension(
        x509.KeyUsage(
            digital_signature=True,
            key_encipherment=False,
            key_cert_sign=True,
            key_agreement=False,
            content_commitment=False,
            data_encipherment=False,
            crl_sign=True,
            encipher_only=False,
            decipher_only=False,
        ),
        critical=True,
    )
    .sign(ca_key, hashes.SHA256())
)

# Server certificate
server_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

server_name = x509.Name([
    x509.NameAttribute(NameOID.COMMON_NAME, "localhost")
])

server_cert = (
    x509.CertificateBuilder()
    .subject_name(server_name)
    .issuer_name(ca_name)
    .public_key(server_key.public_key())
    .serial_number(x509.random_serial_number())
    .not_valid_before(now - timedelta(minutes=5))
    .not_valid_after(now + timedelta(days=90))
    .add_extension(
        x509.SubjectAlternativeName([
            x509.DNSName("localhost"),
            x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
        ]),
        critical=False,
    )
    .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
    .add_extension(
        x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),
        critical=False,
    )
    .sign(ca_key, hashes.SHA256())
)

(out / "ca.crt").write_bytes(
    ca_cert.public_bytes(serialization.Encoding.PEM)
)

(out / "ca.key").write_bytes(
    ca_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
)

(out / "server.crt").write_bytes(
    server_cert.public_bytes(serialization.Encoding.PEM)
)

(out / "server.key").write_bytes(
    server_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
)

print("Certificate generation: OK")
print("CA: certs/ca.crt")
print("Server certificate: certs/server.crt")
print("Server private key: certs/server.key")


