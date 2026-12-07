"""Start a local server and open the browser only once it responds."""
import http.client
import json
import socket
import threading
import time
import webbrowser


def ready(port):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=0.8)
    try:
        conn.request("GET", "/health")
        response = conn.getresponse()
        return response.status == 200 and json.loads(response.read(256)).get("service") == "fieldnote"
    except (OSError, ValueError, AttributeError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def open_when_ready(port):
    for _ in range(60):
        if ready(port):
            url = f"http://127.0.0.1:{port}/"
            print("Fieldnote is ready at", url, flush=True)
            webbrowser.open(url)
            return
        time.sleep(0.25)
    print("Browser launch timed out. Check the server messages above.")


if __name__ == "__main__":
    import uvicorn
    from server import app

    for port in range(8188, 8198):
        if ready(port):
            open_when_ready(port)
            break
        sock = socket.socket()
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            sock.close()
            continue
        threading.Thread(target=open_when_ready, args=(port,), daemon=True).start()
        print("Keep this window open while using Fieldnote. Press Ctrl+C to stop.")
        uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port)).run(sockets=[sock])
        break
    else:
        raise RuntimeError("Ports 8188 through 8197 are busy.")
