# SPDX-License-Identifier: GPL-3.0-or-later
# From the SquidSat film (squidsat-showcase, film/tools).
# Reads an Altium PcbDoc: outline, copper, vias, pads, regions, components and embedded 3D models. Units: mm.
# python pcb.py BOARD.PcbDoc   prints a summary
import olefile,struct,zlib,re,os,sys,numpy as np
MIL=0.0254;U=MIL/10000.   # altium internal unit = 1/10000 mil -> mm
def txt(b):
    out=[];i=0
    while i+4<=len(b):
        n=struct.unpack_from('<I',b,i)[0]&0xffffff;s=b[i+4:i+4+n].rstrip(b'\0').decode('latin1');i+=4+n
        out.append(dict(p.split('=',1) for p in s.split('|') if '=' in p))
    return out
def mm(v):
    m=re.match(r'([-\d.eE+]+)(mil|mm|in)?',v);x=float(m[1]);return x*{'mil':MIL,'mm':1,'in':25.4,None:U}[m[2]]
class Pcb:
    def __init__(s,p):
        o=olefile.OleFileIO(p);R=lambda n:o.openstream(n+'/Data').read() if o.exists(n+'/Data') else b''
        s.board=txt(R('Board6'));s.B={};[s.B.update(b) for b in s.board]
        s.nets=[n.get('NAME','') for n in txt(R('Nets6'))];s.comps=txt(R('Components6'))
        V=[];i=0
        while f'VX{i}' in s.B:
            V.append((int(s.B.get(f'KIND{i}','0')),mm(s.B[f'VX{i}']),mm(s.B[f'VY{i}']),mm(s.B.get(f'CX{i}','0mil')),mm(s.B.get(f'CY{i}','0mil')),float(s.B.get(f'SA{i}','0')),float(s.B.get(f'EA{i}','0')),mm(s.B.get(f'R{i}','0mil'))));i+=1
        s.outline=s._poly(V)
        s.layers={}
        for k,v in s.B.items():
            m=re.match(r'LAYER(\d+)NAME$',k)
            if m:s.layers[int(m[1])]=v
        s.tracks=[];b=R('Tracks6');i=0
        while i<len(b):
            n=struct.unpack_from('<I',b,i+1)[0];d=b[i+5:i+5+n];i+=5+n;x=struct.unpack_from('<5i',d,13);s.tracks.append((d[0],s._h(d),*[q*U for q in x]))
        s.arcs=[];b=R('Arcs6');i=0
        while i<len(b):
            n=struct.unpack_from('<I',b,i+1)[0];d=b[i+5:i+5+n];i+=5+n;cx,cy,r,a0,a1,w=struct.unpack_from('<iiiddi',d,13);s.arcs.append((d[0],s._h(d),cx*U,cy*U,r*U,a0,a1,w*U))
        s.vias=[];b=R('Vias6');i=0
        while i<len(b):
            n=struct.unpack_from('<I',b,i+1)[0];d=b[i+5:i+5+n];i+=5+n;x,y,D,h=struct.unpack_from('<4i',d,13);s.vias.append((struct.unpack_from('<H',d,3)[0],x*U,y*U,D*U,h*U,d[29],d[30]))
        s.pads=[];b=R('Pads6');i=0
        while i<len(b):
            i+=1;S=[]
            for _ in range(6):
                n=struct.unpack_from('<I',b,i)[0];S.append(b[i+4:i+4+n]);i+=4+n
            d=S[4];net=struct.unpack_from('<H',d,3)[0];cp=struct.unpack_from('<H',d,7)[0];g=struct.unpack_from('<9i',d,13);sh=d[49:52];rot,=struct.unpack_from('<d',d,52)
            rr=0
            if len(S[5])>600 and sh[0]==1:
                try:
                    if S[5][0x20c-0]==9:rr=1
                except IndexError:pass
            s.pads.append(dict(name=S[0][1:].decode('latin1'),layer=d[0],net=net,comp=cp,x=g[0]*U,y=g[1]*U,w=g[2]*U,h=g[3]*U,wb=g[6]*U,hb=g[7]*U,hole=g[8]*U,shape=sh[0],rot=rot,plated=d[60]))
        s.regions=[];b=R('Regions6');i=0
        while i<len(b):
            i+=1;n=struct.unpack_from('<I',b,i)[0];d=b[i+4:i+4+n];i+=4+n
            try:
                hc=struct.unpack_from('<H',d,14)[0];pl=struct.unpack_from('<I',d,18)[0];pr=d[22:22+pl].rstrip(b'\0').decode('latin1');j=22+pl;L=[]
                for _ in range(1+hc):
                    m=struct.unpack_from('<I',d,j)[0];j+=4;L.append(np.frombuffer(d,'<f8',2*m,j).reshape(-1,2)*U);j+=16*m
                s.regions.append((d[0],s._h(d),L,dict(p.split('=',1) for p in pr.split('|') if '=' in p)))
            except Exception as e:pass
        s.models={};md=txt(R('Models'));s.modelinfo=md
        for k,m in enumerate(md):
            if o.exists(f'Models/{k}'):
                try:s.models[m['ID']]=(m,zlib.decompress(o.openstream(f'Models/{k}').read()))
                except Exception:pass
        s.bodies=[];b=R('ComponentBodies6');i=0
        while i<len(b):
            i+=1;n=struct.unpack_from('<I',b,i)[0];d=b[i+4:i+4+n];i+=4+n;cp=struct.unpack_from('<H',d,7)[0];pl=struct.unpack_from('<I',d,18)[0];pr=d[22:22+pl].rstrip(b'\0').decode('latin1');P=dict(p.split('=',1) for p in pr.split('|') if '=' in p);P['_c']=cp;P['_l']=d[0]
            try:
                m=struct.unpack_from('<I',d,22+pl)[0];P['_o']=np.frombuffer(d,'<f8',2*m,26+pl).reshape(-1,2)*U
            except Exception:P['_o']=None
            s.bodies.append(P)
        s.texts=o.get_size('Texts6/Data') if o.exists('Texts6/Data') else 0
    def _h(s,d):
        return dict(net=struct.unpack_from('<H',d,3)[0],poly=struct.unpack_from('<H',d,5)[0],comp=struct.unpack_from('<H',d,7)[0])
    def _poly(s,V):
        P=[]
        for k,(kind,x,y,cx,cy,sa,ea,r) in enumerate(V):
            P.append((x,y))
            if kind:
                if ea<sa:ea+=360
                a=np.radians(np.linspace(sa,ea,12));q=np.c_[cx+r*np.cos(a),cy+r*np.sin(a)]
                if np.hypot(*(q[0]-(x,y)))>np.hypot(*(q[-1]-(x,y))):q=q[::-1]
                P+=[tuple(z) for z in q[1:-1]]
        return np.array(P)
if __name__=='__main__':
    for p in sys.argv[1:]:
        q=Pcb(p);o=q.outline;print('##',os.path.basename(p),'size',(o.max(0)-o.min(0)).round(2) if len(o) else None,'comps',len(q.comps),'nets',len(q.nets),'tracks',len(q.tracks),'vias',len(q.vias),'pads',len(q.pads),'regions',len(q.regions),'models',len(q.models),'bodies',len(q.bodies))
        print('   layers',{l:q.layers.get(l) for l in sorted({t[0] for t in q.tracks})})
        print('   nets',q.nets[:14])
