"""ASCII byte-mode QR version 6-L (ISO/IEC 18004). Fixed mask 0."""
def encode(s):
    data=s.encode('ascii')
    if len(data)>134: raise ValueError('Pairing link too long')
    bits=[]
    def push(v,n): bits.extend((v>>i)&1 for i in range(n-1,-1,-1))
    push(4,4);push(len(data),8)
    for b in data:push(b,8)
    push(0,min(4,1088-len(bits)))
    while len(bits)%8:bits.append(0)
    code=[sum(bits[i+j]<<(7-j) for j in range(8)) for i in range(0,len(bits),8)]
    while len(code)<136:code.append(0xec if (len(code)-(len(bits)//8))%2==0 else 0x11)
    def mul(a,b):
        v=0
        while b:
            if b&1:v^=a
            a=(a<<1)^ (0x11d if a&128 else 0)
            b>>=1
        return v
    gen=[1];a=1
    for _ in range(18):
        g=[0]*(len(gen)+1)
        for i,b in enumerate(gen):g[i]^=b;g[i+1]^=mul(b,a)
        gen=g;a=mul(a,2)
    def ecc(block):
        val=block+[0]*18
        for i in range(len(block)):
            c=val[i]
            for j,g in enumerate(gen):val[i+j]^=mul(c,g)
        return val[-18:]
    blocks=[code[:68],code[68:]]; checks=[ecc(b) for b in blocks]
    raw=[x for pair in zip(*blocks) for x in pair]+[x for pair in zip(*checks) for x in pair]
    n=41;q=[[None]*n for _ in range(n)]
    def set(x,y,v):
        if 0<=x<n and 0<=y<n:q[y][x]=int(v)
    for cx,cy in ((3,3),(n-4,3),(3,n-4)):
        for dy in range(-4,5):
            for dx in range(-4,5):
                d=max(abs(dx),abs(dy));set(cx+dx,cy+dy,d not in (2,4))
    for i in range(8,n-8):
        set(i,6,i%2==0);set(6,i,i%2==0)
    for dy in range(-2,3):
        for dx in range(-2,3):set(34+dx,34+dy,max(abs(dx),abs(dy))!=1)
    f=0x77c4
    for i in range(0,6):set(8,i,(f>>i)&1)
    set(8,7,(f>>6)&1);set(8,8,(f>>7)&1);set(7,8,(f>>8)&1)
    for i in range(9,15):set(14-i,8,(f>>i)&1)
    for i in range(8):set(n-1-i,8,(f>>i)&1)
    for i in range(8,15):set(8,n-15+i,(f>>i)&1)
    set(8,n-8,1)
    stream=[(b>>i)&1 for b in raw for i in range(7,-1,-1)]
    j=0;right=n-1
    while right>=1:
        if right==6:right=5
        upward=((right+1)&2)==0
        for v in range(n):
            y=n-1-v if upward else v
            for x in (right,right-1):
                if q[y][x] is None:
                    bit=stream[j] if j<len(stream) else 0;j+=1
                    q[y][x]=bit^int((x+y)%2==0)
        right-=2
    assert j==len(stream)+7,(j,len(stream))
    return [''.join(str(i) for i in row) for row in q]
