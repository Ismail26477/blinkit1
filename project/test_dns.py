import socket

host = "fnxraxbliloeziaskkev.supabase.co"

try:
    ip = socket.gethostbyname(host)
    print(f"{host} resolves to {ip}")
except Exception as e:
    print(f"Failed to resolve {host}: {e}")
