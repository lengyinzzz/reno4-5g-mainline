#!/usr/bin/env python3
# fdt_dump.py — 纯 python 的 dtb 解析器（不需要 dtc，Termux/chroot 都能跑）
# 用法:
#   python3 fdt_dump.py dtb              # 打印整棵树的 dts 形式
#   python3 fdt_dump.py dtb --grep ufs   # 只打印节点名/属性里含 ufs 的部分
#   python3 fdt_dump.py dtb --paths      # 只列节点路径
#   python3 fdt_dump.py dtb --raw /soc/ufshc@1d84000   # 单看某节点的原始十六进制
import struct, sys

FDT_BEGIN_NODE, FDT_END_NODE, FDT_PROP, FDT_NOP, FDT_END = 1, 2, 3, 4, 9

class Node:
    def __init__(self, name, parent=None):
        self.name, self.parent, self.props, self.children = name, parent, {}, []

def parse(path):
    b = open(path, 'rb').read()
    magic, total, off_struct, off_strings, off_rsv, ver, last, cpuid, sz_str, sz_struct = \
        struct.unpack('>10I', b[:40])
    if magic != 0xd00dfeed:
        raise SystemExit(f"不是 FDT/DTB（magic=0x{magic:08x}）")
    strs = b[off_strings:off_strings + sz_str]
    p, end = off_struct, off_struct + sz_struct
    root = None
    cur = None
    while p < end:
        tok, = struct.unpack('>I', b[p:p+4]); p += 4
        if tok == FDT_BEGIN_NODE:
            e = b.index(b'\0', p)
            name = b[p:e].decode('utf-8', 'replace'); p = (e + 4) & ~3
            n = Node(name, cur)
            if cur is None: root = n
            else: cur.children.append(n)
            cur = n
        elif tok == FDT_END_NODE:
            cur = cur.parent
        elif tok == FDT_PROP:
            ln, noff = struct.unpack('>2I', b[p:p+8]); p += 8
            data = b[p:p+ln]; p = (p + ln + 3) & ~3
            e = strs.index(b'\0', noff)
            cur.props[strs[noff:e].decode()] = data
        elif tok == FDT_NOP:
            continue
        elif tok == FDT_END:
            break
        else:
            raise SystemExit(f"未知 token 0x{tok:x} @ {p-4}")
    return root

def path_of(n):
    parts = []
    while n and n.name:
        parts.append(n.name); n = n.parent
    return '/' + '/'.join(reversed(parts))

def fmt(v: bytes) -> str:
    if not v: return ''
    body = v.rstrip(b'\0')
    if body:
        parts = body.split(b'\0')
        if all(p and all(32 <= c < 127 for c in p) for p in parts) and max(len(p) for p in parts) >= 2:
            return ', '.join('"%s"' % x.decode() for x in parts)
    if len(v) % 4 == 0 and len(v) <= 64:
        cells = struct.unpack('>%dI' % (len(v)//4), v)
        return '<' + ' '.join(f'0x{c:x}' for c in cells) + '>'
    h = v.hex()
    return '[' + ' '.join(h[i:i+2] for i in range(0, len(h), 2)) + ']'

def dump(n, out, depth=0, only=None):
    p = path_of(n)
    if only is None or only.lower() in (p + ' ' + ' '.join(n.props)).lower():
        ind = '\t' * depth
        out.append(f'{ind}{n.name or "/"} {{')
        for k, v in n.props.items():
            out.append(f'{ind}\t{k} = {fmt(v)};')
        for c in n.children:
            dump(c, out, depth + 1, only)
        out.append(f'{ind}}};')
    else:
        for c in n.children:
            dump(c, out, depth, only)

def walk(n, fn):
    fn(n)
    for c in n.children: walk(c, fn)


def scan(img, outdir='.'):
    """从 boot.img / 整机分区里扫出所有 FDT 块并导出 + 打印关键属性"""
    import os, struct as st
    b = open(img, 'rb').read()
    magic = st.pack('>I', 0xd00dfeed)
    hits, i = [], 0
    while True:
        i = b.find(magic, i)
        if i < 0: break
        if i % 4 == 0 and i + 40 <= len(b):
            total = st.unpack('>I', b[i+4:i+8])[0]
            if 0x100 <= total <= len(b) - i:
                hits.append((i, total))
        i += 4
    if not hits:
        raise SystemExit("没扫到 FDT 魔数，确认文件是不是 boot.img / dtbo.img")
    os.makedirs(outdir, exist_ok=True)
    keys = ('qcom,msm-id', 'qcom,board-id', 'qcom,pmic-id', 'compatible',
            'ramoops', 'console', 'qcom,uart', 'ufshc', 'dwc3', 'tlmm', 'spmi')
    for n, (off, total) in enumerate(hits):
        out = os.path.join(outdir, f'stock_dtb_{n}.dtb')
        open(out, 'wb').write(b[off:off+total])
        print(f'\n=== [{n}] offset=0x{off:x} size=0x{total:x} -> {out}')
        try:
            root = parse(out)
        except SystemExit as e:
            print('  解析失败:', e); continue
        found = []
        def visit(nd):
            for k, v in nd.props.items():
                kk = k.lower()
                if kk in keys or any(s in kk for s in ('msm-id', 'board-id', 'pmic-id', 'ramoops', 'ufshc', 'dwc3', 'tlmm', 'spmi', 'console')):
                    found.append(f'{path_of(nd):45} {k} = {fmt(v)[:90]}')
            for c in nd.children: visit(c)
        visit(root)
        print('\n'.join(found[:60]) if found else '  （没有关键属性）')
    print(f'\n共 {len(hits)} 个 FDT 块。整树导出看: python3 fdt_dump.py {outdir}/stock_dtb_0.dtb > stock.dts')

def main():
    a = sys.argv[1:]
    if not a: raise SystemExit(__doc__ or "用法: fdt_dump.py <dtb> [--grep X|--paths|--raw PATH]")
    if '--scan' in a:
        scan(a[a.index('--scan') + 1], a[a.index('--out') + 1] if '--out' in a else 'stock_dtb')
        return
    root = parse(a[0])
    if '--paths' in a:
        walk(root, lambda n: print(path_of(n)))
    elif '--raw' in a:
        want = a[a.index('--raw') + 1]
        hit = []
        walk(root, lambda n: hit.append(n) if path_of(n).rstrip('/') == want.rstrip('/') or path_of(n) == want else None)
        if not hit: raise SystemExit("没找到该路径")
        for k, v in hit[0].props.items():
            print(f'{k} = {fmt(v)}   # len={len(v)} hex={v.hex()}')
    else:
        only = a[a.index('--grep') + 1] if '--grep' in a else None
        out = ['/dts-v1/;']
        dump(root, out, 0, only)
        print('\n'.join(out))

if __name__ == '__main__':
    main()
