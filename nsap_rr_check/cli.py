import os
import sys


def classify(data: bytes) -> tuple:
    if len(data) >= 2049:
        return 1, 'error too-large'
    if b'\x00' in data:
        return 1, 'error bad-encoding'
    try:
        line = data.decode('utf-8')
    except UnicodeDecodeError:
        return 1, 'error bad-encoding'
    if '\r' in line or line.count('\n') > 1 or ('\n' in line and not line.endswith('\n')):
        return 1, 'error extra-line'
    if line.endswith('\n'):
        line = line[:-1]
    if any(char in line for char in '();'):
        return 1, 'error bad-shape'
    tokens = [piece for part in line.split('\t') for piece in part.split(' ') if piece]
    if tokens and all('A' <= char <= 'Z' or 'a' <= char <= 'z' for char in tokens[0]):
        if tokens[0].lower() != 'nsap':
            return 1, 'error bad-type'
        tokens = tokens[1:]
    if len(tokens) != 1:
        return 1, 'error bad-shape'
    value = tokens[0]
    if not value.startswith('0x'):
        return 1, 'error bad-prefix'
    digits = []
    for char in value[2:]:
        if char == '.':
            continue
        if not ('0' <= char <= '9' or 'a' <= char <= 'f' or 'A' <= char <= 'F'):
            return 1, 'error bad-digit'
        digits.append(char.lower())
    if len(digits) % 2:
        return 1, 'error bad-length'
    return 0, 'nsap:' + ''.join(digits)


def main() -> int:
    args = sys.argv[1:]
    if len(args) == 1 and args[0] in ('-h', '--help'):
        print('usage: nsap-rr-check <file>')
        return 0
    if len(args) != 1 or args[0].startswith('-'):
        print('nsap-rr-check: usage error', file=sys.stderr)
        return 2
    try:
        fd = os.open(args[0], os.O_RDONLY)
        try:
            data = os.read(fd, 2049)
        finally:
            os.close(fd)
    except OSError:
        print('nsap-rr-check: unreadable', file=sys.stderr)
        return 2
    code, output = classify(data)
    print(output)
    return code


if __name__ == '__main__':
    sys.exit(main())
