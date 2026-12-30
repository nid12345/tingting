#!/usr/bin/env python3
# Minimal pure-python SMB2 client (dialect <=2.1, NTLMv2, optional signing).
# Router has no smbclient/mount.cifs; this covers NAS shares for music scan/stream:
# negotiate, session setup, tree connect, list dir, read range, close.
import socket, struct, hashlib, hmac, os, time

def _md4(data):
    # RFC1320 MD4 (hashlib often lacks it under OpenSSL3)
    def lrot(v, n): return ((v << n) | (v >> (32 - n))) & 0xffffffff
    msg = bytearray(data); bitlen = (len(data) * 8) & 0xffffffffffffffff
    msg.append(0x80)
    while len(msg) % 64 != 56: msg.append(0)
    msg += struct.pack('<Q', bitlen)
    A, B, C, D = 0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476
    F = lambda x, y, z: (x & y) | (~x & z)
    G = lambda x, y, z: (x & y) | (x & z) | (y & z)
    H = lambda x, y, z: x ^ y ^ z
    for off in range(0, len(msg), 64):
        X = struct.unpack('<16I', msg[off:off+64]); a, b, c, d = A, B, C, D
        rounds = [(F, [0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15], [3,7,11,19], 0),
                  (G, [0,4,8,12,1,5,9,13,2,6,10,14,3,7,11,15], [3,5,9,13], 0x5a827999),
                  (H, [0,8,4,12,2,10,6,14,1,9,5,13,3,11,7,15], [3,9,11,15], 0x6ed9eba1)]
        for fn, ks, ss, const in rounds:
            for i, k in enumerate(ks):
                s = ss[i % 4]
                if i % 4 == 0: a = lrot((a + fn(b, c, d) + X[k] + const) & 0xffffffff, s)
                elif i % 4 == 1: d = lrot((d + fn(a, b, c) + X[k] + const) & 0xffffffff, s)
                elif i % 4 == 2: c = lrot((c + fn(d, a, b) + X[k] + const) & 0xffffffff, s)
                else: b = lrot((b + fn(c, d, a) + X[k] + const) & 0xffffffff, s)
        A = (A + a) & 0xffffffff; B = (B + b) & 0xffffffff
        C = (C + c) & 0xffffffff; D = (D + d) & 0xffffffff
    return struct.pack('<4I', A, B, C, D)

class SMBError(Exception):
    def __init__(self, msg, status=None):
        super().__init__(msg); self.status = status

STATUS = {0xC0000022: '拒绝访问（账号/密码或共享权限不对）',
          0xC000006D: '登录失败（用户名或密码不对）',
          0xC00000CC: '共享不存在', 0xC0000034: '路径不存在',
          0xC000003A: '路径不存在', 0x80000006: '没有更多文件'}

class SMB2:
    def __init__(self, host, share, user='', password='', domain='', port=445, timeout=15):
        self.host, self.share = host, share.strip('\\/')
        self.user, self.password, self.domain = user, password, domain
        self.port, self.timeout = port, timeout
        self.sock = None; self.mid = 0; self.session_id = 0; self.tree_id = 0
        self.sign_key = None; self.signing = False

    # ---- transport / packet ----
    def _send(self, cmd, body, sign=False):
        flags = 0x00000008 if (sign and self.sign_key) else 0
        hdr = struct.pack('<4sHHIHHIIQIIQ16s', b'\xfeSMB', 64, 1, 0, cmd, 64,
                          flags, 0, self.mid, 0, self.tree_id, self.session_id, b'\x00' * 16)
        self.mid += 1
        pkt = hdr + body
        if flags:
            sig = hmac.new(self.sign_key, pkt, hashlib.sha256).digest()[:16]
            pkt = pkt[:48] + sig + pkt[64:]
        self.sock.sendall(struct.pack('>I', len(pkt)) + pkt)
        return self._recv()

    def _recv(self):
        def exact(n):
            buf = b''
            while len(buf) < n:
                chunk = self.sock.recv(n - len(buf))
                if not chunk: raise SMBError('连接被关闭')
                buf += chunk
            return buf
        ln = struct.unpack('>I', exact(4))[0] & 0xffffff
        if ln < 64 or ln > 8 * 1024 * 1024: raise SMBError('响应异常')
        pkt = exact(ln)
        if pkt[:4] != b'\xfeSMB': raise SMBError('不是 SMB2 服务')
        status = struct.unpack_from('<I', pkt, 8)[0]
        self.tree_id = struct.unpack_from('<I', pkt, 36)[0] or self.tree_id
        sid = struct.unpack_from('<Q', pkt, 40)[0]
        if sid: self.session_id = sid
        return status, pkt[64:]

    def _check(self, status, ok=(0,)):
        if status not in ok:
            raise SMBError(STATUS.get(status, 'SMB 错误 0x%08x' % status), status)

    # ---- NTLM ----
    def _ntlm1(self):
        flags = 0x00000001 | 0x00000004 | 0x00000200 | 0x00008000 | 0x00080000 | 0x00800000 | 0x02000000 | 0x20000000 | 0x80000000
        return (b'NTLMSSP\x00' + struct.pack('<II', 1, flags)
                + struct.pack('<HHI', 0, 0, 32) + struct.pack('<HHI', 0, 0, 32)
                + b'\x06\x01\xb1\x1d\x00\x00\x00\x0f')

    def _ntlm3(self, token):
        # token: NTLMSSP type2 (possibly inside SPNEGO)
        i = token.find(b'NTLMSSP\x00')
        if i < 0: raise SMBError('服务器不支持 NTLM 登录')
        t = token[i:]
        if len(t) < 48: raise SMBError('登录挑战异常')
        chal = t[24:32]
        ti_len, _, ti_off = struct.unpack_from('<HHI', t, 40)
        target_info = t[ti_off:ti_off + ti_len]
        user, pw, dom = self.user, self.password, self.domain
        flags = 0x00000001 | 0x00000004 | 0x00000200 | 0x00008000 | 0x00080000 | 0x00800000 | 0x02000000 | 0x20000000 | 0x80000000
        if not user and not pw:
            lm = nt = b''  # anonymous/guest
        else:
            ntowf = hmac.new(_md4(pw.encode('utf-16le')),
                             (user.upper() + dom).encode('utf-16le'), hashlib.md5).digest()
            client_chal = os.urandom(8)
            ts = struct.pack('<Q', int((time.time() + 11644473600) * 10000000))
            blob = b'\x01\x01\x00\x00\x00\x00\x00\x00' + ts + client_chal + b'\x00' * 4 + target_info + b'\x00' * 4
            proof = hmac.new(ntowf, chal + blob, hashlib.md5).digest()
            nt = proof + blob
            lm = hmac.new(ntowf, chal + client_chal, hashlib.md5).digest() + client_chal
            self.sign_key = hmac.new(ntowf, proof, hashlib.md5).digest()
        fields = [lm, nt, dom.encode('utf-16le'), user.encode('utf-16le'),
                  b'MUSIC'.decode().encode('utf-16le'), b'']
        base = 72; off = base; heads = b''; payload = b''
        for f in fields:
            heads += struct.pack('<HHI', len(f), len(f), off if f else base)
            payload += f; off += len(f)
        return (b'NTLMSSP\x00' + struct.pack('<I', 3) + heads
                + struct.pack('<I', flags) + b'\x06\x01\xb1\x1d\x00\x00\x00\x0f' + payload)

    # ---- session ----
    def connect(self):
        self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        self.sock.settimeout(self.timeout)
        dialects = struct.pack('<HH', 0x0202, 0x0210)
        body = struct.pack('<HHHHI16sQ', 36, 2, 1, 0, 0, os.urandom(16), 0) + dialects
        status, resp = self._send(0, body)
        self._check(status)
        if len(resp) < 64: raise SMBError('协商响应异常')
        sec_mode = struct.unpack_from('<H', resp, 2)[0]
        self.signing = bool(sec_mode & 0x0002)
        token = self._ntlm1()
        for attempt in range(2):
            body = struct.pack('<HBBIIHHQ', 25, 0, 1, 0, 0, 88, len(token), 0) + token
            status, resp = self._send(1, body, sign=bool(attempt and self.signing))
            if status == 0:
                return self
            if status != 0xC0000016:
                self._check(status)
            if len(resp) < 8: raise SMBError('登录响应异常')
            off, ln = struct.unpack_from('<HH', resp, 4)
            chal = resp[off - 64:off - 64 + ln] if off >= 64 else resp[:ln]
            token = self._ntlm3(chal)
        raise SMBError('登录失败')

    def tree(self):
        path = ('\\\\' + self.host + '\\' + self.share).encode('utf-16le')
        body = struct.pack('<HHHH', 9, 0, 72, len(path)) + path
        status, resp = self._send(3, body, sign=self.signing)
        self._check(status)
        return self

    def open(self):
        self.connect(); self.tree(); return self

    def close(self):
        try:
            if self.sock: self.sock.close()
        except Exception: pass
        self.sock = None

    def __enter__(self): return self.open()
    def __exit__(self, *a): self.close()

    # ---- file ops ----
    def _create(self, path, directory=False):
        name = path.strip('\\').replace('/', '\\').encode('utf-16le')
        access = 0x00000001 | 0x00000080 | 0x00100000
        opts = 0x00000001 if directory else 0x00000040
        body = (struct.pack('<HBBI', 57, 0, 0, 2) + struct.pack('<Q', 0)
                + struct.pack('<IIII', access, 0, 0x07, 1)
                + struct.pack('<IHHII', opts, 120 if name else 0, len(name), 0, 0) + name)
        status, resp = self._send(5, body, sign=self.signing)
        self._check(status)
        if len(resp) < 80: raise SMBError('打开文件失败')
        eof = struct.unpack_from('<Q', resp, 48)[0]
        attrs = struct.unpack_from('<I', resp, 56)[0]
        return resp[64:80], eof, attrs

    def _close_handle(self, fid):
        try:
            self._send(6, struct.pack('<HHI', 24, 0, 0) + fid, sign=self.signing)
        except Exception: pass

    def listdir(self, path=''):
        fid, _, _ = self._create(path, directory=True)
        out = []; first = True
        try:
            while True:
                name = '*'.encode('utf-16le')
                body = (struct.pack('<HBI', 33, 3, 1 if first else 0)
                        + struct.pack('<I', 0) + fid
                        + struct.pack('<HHI', 96, len(name), 65536) + name)
                first = False
                status, resp = self._send(14, body, sign=self.signing)
                if status == 0x80000006: break
                self._check(status)
                if len(resp) < 8: break
                off, ln = struct.unpack_from('<HH', resp, 2)
                buf = resp[off - 64:off - 64 + ln] if off >= 64 else resp[8:8 + ln]
                pos = 0
                while pos + 94 <= len(buf):
                    nxt = struct.unpack_from('<I', buf, pos)[0]
                    eof = struct.unpack_from('<Q', buf, pos + 40)[0]
                    attrs = struct.unpack_from('<I', buf, pos + 56)[0]
                    write = struct.unpack_from('<Q', buf, pos + 24)[0]
                    nlen = struct.unpack_from('<I', buf, pos + 90)[0]
                    nm = buf[pos + 94:pos + 94 + nlen].decode('utf-16le', 'replace')
                    if nm not in ('.', '..'):
                        out.append({'name': nm, 'dir': bool(attrs & 0x10),
                                    'size': eof, 'mtime': int(write / 10000000 - 11644473600) if write else 0})
                    if not nxt: break
                    pos += nxt
                if len(out) > 20000: break
        finally:
            self._close_handle(fid)
        return out

    def read_range(self, path, offset, length):
        fid, eof, _ = self._create(path)
        try:
            data = b''; pos = offset
            while len(data) < length and pos < eof:
                want = min(1048576, length - len(data))
                body = (struct.pack('<HBBI', 49, 0, 0, want)
                        + struct.pack('<Q', pos) + fid
                        + struct.pack('<IIIHH', 0, 0, 0, 0, 0))
                status, resp = self._send(8, body, sign=self.signing)
                if status == 0xC0000011: break  # EOF
                self._check(status)
                if len(resp) < 16: break
                doff = resp[2]; dlen = struct.unpack_from('<I', resp, 4)[0]
                chunk = resp[doff - 64:doff - 64 + dlen] if doff >= 64 else resp[16:16 + dlen]
                if not chunk: break
                data += chunk; pos += len(chunk)
            return data, eof
        finally:
            self._close_handle(fid)
