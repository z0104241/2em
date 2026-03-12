"""2em 개발 서버 실행 (FE + BE 동시 실행)"""

import subprocess
import sys
import os
import signal

ROOT = os.path.dirname(os.path.abspath(__file__))


def main():
    procs = []

    # Backend
    procs.append(subprocess.Popen(
        [os.path.join(ROOT, "backend", ".venv", "bin", "uvicorn"),
         "app.main:app", "--reload", "--port", "8000"],
        cwd=os.path.join(ROOT, "backend"),
    ))

    # Frontend
    procs.append(subprocess.Popen(
        ["npm", "run", "dev"],
        cwd=os.path.join(ROOT, "frontend"),
    ))

    print("Backend:  http://localhost:8000")
    print("Frontend: http://localhost:3000")
    print("종료: Ctrl+C")

    try:
        for p in procs:
            p.wait()
    except KeyboardInterrupt:
        for p in procs:
            p.send_signal(signal.SIGTERM)
        for p in procs:
            p.wait()


if __name__ == "__main__":
    main()
