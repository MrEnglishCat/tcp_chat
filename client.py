import asyncio, sys, ssl, hashlib, subprocess, logging, platform
from datetime import datetime

HOST = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8888
FP = sys.argv[3].lower() if len(sys.argv) > 3 else None

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def notify_linux(title, message, urgency="normal"):
    try:
        subprocess.run(
            ["notify-send", "-u", urgency, title, message], check=False, timeout=5
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        logger.debug(f"notify-send недоступен: {e}")


def notify_windows(title, message):
    try:
        ps_script = f"""
        [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
        [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
        
        $template = @"
        <toast>
            <visual>
                <binding template="ToastGeneric">
                    <text>{title}</text>
                    <text>{message}</text>
                </binding>
            </visual>
        </toast>
"@
        
        $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
        $xml.LoadXml($template)
        $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
        [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("PythonChat").Show($toast)
        """
        subprocess.run(
            ["powershell", "-Command", ps_script],
            check=False,
            timeout=5,
            capture_output=True,
        )
    except Exception as e:
        logger.debug(f"Toast уведомление недоступно: {e}")


def notify(title, message, urgency="normal"):
    logger.info("Уведомление [%s]: %s — %s", urgency, title, message)

    system = platform.system()
    if system == "Linux":
        notify_linux(title, message, urgency)
    elif system == "Windows":
        notify_windows(title, message)
    else:
        logger.debug(f"Уведомления не поддерживаются на {system}")


def get_timestamp():
    return datetime.now().strftime("[%H:%M:%S]")


async def receive(reader):
    while True:
        data = await reader.read(1024)
        if not data:
            print("\nСоединение закрыто сервером")
            break

        text = data.decode(errors="replace")

        if ": " in text and not text.startswith("*") and "Service Message" not in text:
            timestamp = get_timestamp()
            text = f"{timestamp} {text}"
            notify("Новое сообщение", "У вас новое сообщение в чате")

        print(text, end="", flush=True)


async def send(writer):
    loop = asyncio.get_running_loop()
    while True:
        line = await loop.run_in_executor(None, sys.stdin.readline)
        if not line:
            break

        timestamp = get_timestamp()
        print(f"{timestamp} You: {line.strip()}")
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
    done, pending = await asyncio.wait({recv, snd}, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    writer.close()
    await writer.wait_closed()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except ConnectionRefusedError:
        print(
            f"Не удалось подключиться к {HOST}:{PORT}. Укажите другие данные подключения."
        )
    except KeyboardInterrupt:
        print("\nОстановка клиента пользователем.")
