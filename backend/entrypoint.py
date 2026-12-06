import os
import pwd
import sys


def _give_directory_to(user, path):
    os.makedirs(path, exist_ok=True)
    os.chown(path, user.pw_uid, user.pw_gid)


def main():
    command = sys.argv[1:]
    if not command:
        raise SystemExit("entrypoint requires a command")

    if os.geteuid() == 0:
        user = pwd.getpwnam("app")
        _give_directory_to(user, os.environ.get("LOG_DIR", "/logs"))
        os.setgid(user.pw_gid)
        os.setuid(user.pw_uid)

    os.execvp(command[0], command)


if __name__ == "__main__":
    main()
