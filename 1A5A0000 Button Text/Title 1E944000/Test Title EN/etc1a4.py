"""AI DISCLOSURE:
This file was generated with the assistance of AI (Claude Code). 
The author has reviewed and tested the output. This file only serves 
as a temporary repacker for the Title.arc logo.
"""

import numpy as np
TAB=np.array([[2,8],[5,17],[9,29],[13,42],[18,60],[24,80],[33,106],[47,183]])
MOD=np.stack([TAB[:,0],TAB[:,1],-TAB[:,0],-TAB[:,1]],1)  # idx = msb<<1|lsb

def block_order(w,h):
    """yield (bx,by) pixel origins of 4x4 blocks in 3DS storage order"""
    for ty in range(0,h,8):
        for tx in range(0,w,8):
            for dy,dx in ((0,0),(0,4),(4,0),(4,4)):
                yield tx+dx,ty+dy

def decode(data,w,h):
    img=np.zeros((h,w,4),np.uint8)
    for n,(bx,by) in enumerate(block_order(w,h)):
        a=int.from_bytes(data[n*16:n*16+8],'little')
        c=int.from_bytes(data[n*16+8:n*16+16],'little')
        hi=c>>32; flip=hi&1; diff=(hi>>1)&1
        t=[(hi>>5)&7,(hi>>2)&7]
        if diff:
            def s3(v): return v-8 if v>=4 else v
            b1=[(hi>>27)&31,(hi>>19)&31,(hi>>11)&31]
            d=[s3((hi>>24)&7),s3((hi>>16)&7),s3((hi>>8)&7)]
            b2=[b1[i]+d[i] for i in range(3)]
            e=lambda v:(v<<3)|(v>>2)
            cols=[[e(v) for v in b1],[e(v) for v in b2]]
        else:
            cols=[[((hi>>28)&15)*17,((hi>>20)&15)*17,((hi>>12)&15)*17],
                  [((hi>>24)&15)*17,((hi>>16)&15)*17,((hi>>8)&15)*17]]
        for x in range(4):
            for y in range(4):
                i=x*4+y
                sb=(y>=2) if flip else (x>=2)
                idx=(((c>>(i+16))&1)<<1)|((c>>i)&1)
                m=MOD[t[sb],idx]
                rgb=[min(255,max(0,v+m)) for v in cols[sb]]
                al=((a>>(i*4))&15)*17
                img[by+y,bx+x]=rgb+[al]
    return img

def _best_half(px):
    """px: (N,8,3) int -> (err, base444 (N,3), table (N,), idx (N,8))"""
    N=px.shape[0]
    best_err=np.full(N,1<<60,np.int64); best_base=np.zeros((N,3),int); best_t=np.zeros(N,int); best_idx=np.zeros((N,8),int)
    avg=px.mean(1)
    cand=[]
    q=np.clip(np.round(avg/17),0,15).astype(int)
    for dr in (-1,0,1):
        for dg in (-1,0,1):
            for db in (-1,0,1):
                cand.append(np.clip(q+[dr,dg,db],0,15))
    for base4 in cand:
        base=base4*17
        for t in range(8):
            vals=np.clip(base[:,None,:]+MOD[t][None,:,None],0,255)  # N,4,3
            # weighted error (luma-ish)
            dif=px[:,:,None,:]-vals[:,None,:,:]  # N,8,4,3
            e=(dif*dif*np.array([3,6,1])).sum(-1)  # N,8,4
            idx=e.argmin(-1); err=e.min(-1).sum(-1)
            m=err<best_err
            best_err[m]=err[m]; best_base[m]=base4[m]; best_t[m]=t; best_idx[m]=idx[m]
    return best_err,best_base,best_t,best_idx

def encode(img):
    """img: (h,w,4) uint8, h,w multiples of 8 -> bytes (ETC1A4, 3DS tiled)"""
    h,w,_=img.shape
    order=list(block_order(w,h))
    blocks=np.stack([img[by:by+4,bx:bx+4] for bx,by in order]).astype(int)  # N,4(y),4(x),4
    N=len(order)
    # pixel list in i=x*4+y order
    P=blocks.transpose(0,2,1,3).reshape(N,16,4)  # index x*4+y
    rgb=P[:,:,:3]; alpha=P[:,:,3]
    # premultiply-free: fully transparent pixels -> don't care; set to block mean of opaque to help
    # subblock pixel sets
    i_all=np.arange(16); xs=i_all//4; ys=i_all%4
    sets={0:(np.where(xs<2)[0],np.where(xs>=2)[0]),1:(np.where(ys<2)[0],np.where(ys>=2)[0])}
    res={}
    for flip,(s1,s2) in sets.items():
        r1=_best_half(rgb[:,s1]); r2=_best_half(rgb[:,s2])
        res[flip]=(r1[0]+r2[0],r1,r2,s1,s2)
    use1=res[1][0]<res[0][0]
    out=bytearray()
    for n in range(N):
        flip=int(use1[n]); _,r1,r2,s1,s2=res[flip]
        b1,b2=[int(v) for v in r1[1][n]],[int(v) for v in r2[1][n]]
        hi=(b1[0]<<28)|(b2[0]<<24)|(b1[1]<<20)|(b2[1]<<16)|(b1[2]<<12)|(b2[2]<<8)|(int(r1[2][n])<<5)|(int(r2[2][n])<<2)|flip
        lo=0
        for k,i in enumerate(s1.tolist()):
            v=int(r1[3][n][k]); lo|=((v>>1)<<(i+16))|((v&1)<<i)
        for k,i in enumerate(s2.tolist()):
            v=int(r2[3][n][k]); lo|=((v>>1)<<(i+16))|((v&1)<<i)
        a=0
        for i in range(16):
            a|=int(round(alpha[n,i]/17))<<(i*4)
        out+=a.to_bytes(8,'little')+int((int(hi)<<32)|int(lo)).to_bytes(8,'little')
    return bytes(out)
