import ssl, os, tempfile, datetime, ipaddress, asyncio
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from .utils import generate_service_message

HOST, PORT = "0.0.0.0", 8888
clients = {}  # writer -> имя


def make_ssl_context(common_name="localhost", ips=("127.0.0.1",)):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common_name)])
    now = datetime.datetime.now(datetime.timezone.utc)
    san = [x509.DNSName(common_name)] + [
        x509.IPAddress(ipaddress.ip_address(i)) for i in ips
    ]
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=1))
        .not_valid_after(now + datetime.timedelta(days=365))
        .add_extension(x509.SubjectAlternativeName(san), critical=False)
        .sign(key, hashes.SHA256())
    )
    cert_pem = cert.public_bytes(serialization.Encoding.PEM)
    key_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    )
    fingerprint = cert.fingerprint(hashes.SHA256()).hex()

    cf = tempfile.NamedTemporaryFile(delete=False, suffix=".pem")
    kf = tempfile.NamedTemporaryFile(delete=False, suffix=".pem")
    try:
        cf.write(cert_pem)
        cf.close()
        kf.write(key_pem)
        kf.close()
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cf.name, kf.name)
    finally:
        os.unlink(cf.name)
        os.unlink(kf.name)
    return ctx, fingerprint


async def broadcast(text, sender=None):
    for w in list(clients):
        if w is sender:
            continue
        try:
            w.write((text + "\n").encode())
            await w.drain()
        except Exception:
            clients.pop(w, None)


async def handle(reader, writer):
    writer.write("Ваше имя: ".encode())
    await writer.drain()
    data = await reader.readline()
    name = data.decode().strip() or str(writer.get_extra_info("peername"))
    clients[writer] = name
    print(f"{name} подключился")
    service_message = f"{name} вошёл в чат"
    await broadcast(generate_service_message(service_message), writer)
    try:
        while True:
            line = await reader.readline()
            if not line:
                break
            msg = line.decode(errors="replace").strip()
            if msg:
                print(f"{name}: {msg}")
                await broadcast(f"{name}: {msg}", writer)
    except ConnectionError:
        pass
    finally:
        clients.pop(writer, None)
        writer.close()
        print(f"{name} отключился")
        await broadcast(generate_service_message(f"* {name} вышел из чата"))


async def main():
    ctx, fp = make_ssl_context("localhost", ips=("127.0.0.1",))  # добавьте свой IP
    server = await asyncio.start_server(handle, HOST, PORT, ssl=ctx)
    print(f"Сервер слушает {HOST}:{PORT} (TLS)")
    print(f"SHA256 отпечаток: {fp}")
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Остановка сервера пользователем.")
