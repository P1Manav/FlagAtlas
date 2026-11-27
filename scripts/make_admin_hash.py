"""Utility script to generate bcrypt hash for FlagAtlas admin password."""

import getpass
import sys
import bcrypt


def main() -> None:
    if len(sys.argv) > 1:
        pwd = sys.argv[1]
    else:
        pwd = getpass.getpass("Enter FlagAtlas Admin Password to hash: ")

    if not pwd:
        print("Error: Password cannot be empty.", file=sys.stderr)
        sys.exit(1)

    hashed = bcrypt.hashpw(pwd.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    print("\nGenerated bcrypt hash for FLAGATLAS_ADMIN_PASSWORD_HASH:\n")
    print(hashed)
    print("\nAdd to your .env:")
    print(f"FLAGATLAS_ADMIN_PASSWORD_HASH={hashed}\n")


if __name__ == "__main__":
    main()
