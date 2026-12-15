import asyncio, sys, ssl, hashlib

HOST = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8888
FP = sys.argv[3].lower() if len(sys.argv) > 3 else None


async def receive(reader):
    while True:
        data = await reader.read(1024)
        if not data:
            print("\nСоединение закрыто сервером")
            break
        print(data.decode(errors="replace"), end="\n", flush=True)


async def send(writer):
    loop = asyncio.get_running_loop()
    while True:
        line = await loop.run_in_executor(None, sys.stdin.readline)
        if not line:
            break
        writer.write(line.encode())
        await writer.drain()


async def main():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    reader, writer = await asyncio.open_connection(HOST, PORT, ssl=ctx)
    if FP:
        der = writer.get_extra_info("ssl_object").getpeercert(binary_form=True)
        if hashlib.sha256(der).hexdigest() != FP:
            print("Отпечаток сертификата не совпал, отключаюсь")
            writer.close()
            return
    recv = asyncio.create_task(receive(reader))
    snd = asyncio.create_task(send(writer))
    await asyncio.wait({recv, snd}, return_when=asyncio.FIRST_COMPLETED)
    writer.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except ConnectionRefusedError:
        print(
            f"Не удалось подключиться к {HOST}:{PORT}. Укажите другие данные подключения."
        )
    except KeyboardInterrupt:
        print("Остановка клиента пользователем.")
