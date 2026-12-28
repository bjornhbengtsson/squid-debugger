# SPDX-License-Identifier: GPL-3.0-or-later
# From the SquidSat film (squidsat-showcase, film/tools).
# PcbDoc -> textures (copper / mask / silk / current map) + component meshes, for flightkit.board.add_board
# python board_prep.py BOARD.PcbDoc OUT_FOLDER
import sys,os,tempfile,math,heapq,pickle,json,hashlib,numpy as np,cv2
try:import cairo                     # pycairo: complete on Windows
except ImportError:import cairocffi as cairo
from collections import defaultdict
from pcb import Pcb,mm
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool,XCAFDoc_ColorType
from OCP.collections import Sequence_TDF_Label as TDF_LabelSequence
from OCP.Quantity import Quantity_Color
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_FACE,TopAbs_SOLID,TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from OCP.BRep import BRep_Tool
from OCP.TopLoc import TopLoc_Location
from OCP.IFSelect import IFSelect_RetDone
CACHE=os.path.join(tempfile.gettempdir(),'altium-models');os.makedirs(CACHE,exist_ok=True)
def step_mesh(data,defl=.06):
    key=CACHE+'/'+hashlib.md5(data).hexdigest()+'.pkl'
    if os.path.exists(key):return pickle.load(open(key,'rb'))
    fn=CACHE+'/t.step';open(fn,'wb').write(data);out=[]
    r=STEPCAFControl_Reader();r.SetColorMode(True)
    if r.ReadFile(fn)==IFSelect_RetDone:
        doc=TDocStd_Document(TCollection_ExtendedString('x'));r.Transfer(doc)
        st=XCAFDoc_DocumentTool.ShapeTool_s(doc.Main());ct=XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
        L=TDF_LabelSequence();st.GetFreeShapes(L);G=defaultdict(lambda:[[],[],0])
        def col(s):
            c=Quantity_Color()
            for t in(XCAFDoc_ColorType.XCAFDoc_ColorSurf,XCAFDoc_ColorType.XCAFDoc_ColorGen):
                if ct.GetColor(s,t,c):return (round(c.Red(),3),round(c.Green(),3),round(c.Blue(),3))
        for i in range(1,L.Length()+1):
            sh=st.GetShape_s(L.Value(i));BRepMesh_IncrementalMesh(sh,defl,False,.5,True)
            def faces(s,cd):
                e=TopExp_Explorer(s,TopAbs_FACE)
                while e.More():
                    f=TopoDS.Face(e.Current());c=col(f) or cd or (.5,.5,.5);loc=TopLoc_Location();t=BRep_Tool.Triangulation_s(f,loc)
                    if t:
                        T=loc.Transformation();g=G[c];b=g[2]
                        for k in range(1,t.NbNodes()+1):
                            p=t.Node(k).Transformed(T);g[0].append((p.X(),p.Y(),p.Z()))
                        for k in range(1,t.NbTriangles()+1):
                            a_,b_,c_=t.Triangle(k).Get()
                            if f.Orientation()==TopAbs_REVERSED:a_,b_=b_,a_
                            g[1].append((a_-1+b,b_-1+b,c_-1+b))
                        g[2]+=t.NbNodes()
                    e.Next()
            e=TopExp_Explorer(sh,TopAbs_SOLID);n=0
            while e.More():faces(e.Current(),col(e.Current()));n+=1;e.Next()
            if not n:faces(sh,None)
        out=[(c,np.array(v,float),np.array(t,int)) for c,(v,t,_) in G.items() if t]
    pickle.dump(out,open(key,'wb'));return out
def rot(ax,a):
    a=math.radians(a);c,s=math.cos(a),math.sin(a)
    return np.array({'x':[[1,0,0],[0,c,-s],[0,s,c]],'y':[[c,0,s],[0,1,0],[-s,0,c]],'z':[[c,-s,0],[s,c,0],[0,0,1]]}[ax])
def run(path,od,PX=4096):
    name=os.path.basename(os.path.normpath(od))
    q=Pcb(path);mn,mx=q.outline.min(0),q.outline.max(0);S=PX/(mx-mn).max();W,H=[int(round(v)) for v in (mx-mn)*S];os.makedirs(od,exist_ok=True)
    def ctx():
        sf=cairo.ImageSurface(cairo.FORMAT_A8,W,H);c=cairo.Context(sf);c.translate(0,H);c.scale(S,-S);c.translate(-mn[0],-mn[1]);c.set_line_cap(cairo.LINE_CAP_ROUND);return sf,c
    def arr(sf):sf.flush();return np.frombuffer(sf.get_data(),np.uint8).reshape(H,sf.get_stride())[:,:W].copy()
    def track(c,t):c.set_line_width(t[6]);c.move_to(t[2],t[3]);c.line_to(t[4],t[5]);c.stroke()
    def arc(c,a):c.set_line_width(a[7]);c.new_path();c.arc(a[2],a[3],a[4],math.radians(a[5]),math.radians(a[6]));c.stroke()
    def poly(c,L):
        c.new_path()
        for P in L:
            if len(P)<3:continue
            c.move_to(*P[0]);[c.line_to(*p) for p in P[1:]];c.close_path()
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD);c.fill()
    def pad(c,p,bot=False,g=0):
        w,h=(p['wb'],p['hb']) if bot else (p['w'],p['h']);w+=2*g;h+=2*g;c.save();c.translate(p['x'],p['y']);c.rotate(math.radians(p['rot']))
        if p['shape']==1:
            r=min(w,h)/2;c.new_path();c.set_line_width(2*r);d=(max(w,h)-2*r)/2
            (c.move_to(-d,0),c.line_to(d+1e-6,0)) if w>=h else (c.move_to(0,-d),c.line_to(0,d+1e-6));c.stroke()
        else:c.rectangle(-w/2,-h/2,w,h);c.fill()
        c.restore()
    res={}
    for side,ly,sk in(('top',1,33),('bot',32,34)):
        sf,c=ctx();[track(c,t) for t in q.tracks if t[0]==ly];[arc(c,a) for a in q.arcs if a[0]==ly];sig=arr(sf)
        [poly(c,r[2]) for r in q.regions if r[0]==ly and r[3].get('KIND','0')=='0'];[pad(c,p,ly==32) for p in q.pads if p['layer'] in(ly,74)]
        for v in q.vias:c.new_path();c.arc(v[1],v[2],v[3]/2,0,7);c.fill()
        cu=arr(sf);sf,c=ctx();[pad(c,p,ly==32,.05) for p in q.pads if p['layer'] in(ly,74)];ex=arr(sf)
        sf,c=ctx();[track(c,t) for t in q.tracks if t[0]==sk];[arc(c,a) for a in q.arcs if a[0]==sk];[poly(c,r[2]) for r in q.regions if r[0]==sk];si=arr(sf)
        sf,c=ctx()
        for v in q.vias:c.new_path();c.arc(v[1],v[2],v[4]/2,0,7);c.fill()
        for p in q.pads:
            if p['hole']>0:c.new_path();c.arc(p['x'],p['y'],p['hole']/2,0,7);c.fill()
        ho=arr(sf);cv2.imwrite(f'{od}/{side}_masks.png',cv2.merge([si,ex,cu]));cv2.imwrite(f'{od}/{side}_hole.png',ho)
        # current map: distance along each net from its driving pad
        dm=np.zeros((H,W),np.float32);am=np.zeros((H,W),np.uint8);nets=defaultdict(list)
        for t in q.tracks:
            if t[0] in(1,32,2,3) and t[1]['net']!=65535:nets[t[1]['net']].append(t)
        N=len(q.nets);out=[]
        for net,ts in nets.items():
            nm=q.nets[net] if net<N else ''
            if nm.upper() in('GND','AGND','PGND'):continue
            key=lambda x,y:(round(x*20),round(y*20));G=defaultdict(list)
            for t in ts:
                a,b=key(t[2],t[3]),key(t[4],t[5]);l=math.hypot(t[4]-t[2],t[5]-t[3]);G[a].append((b,l));G[b].append((a,l))
            P=[p for p in q.pads if p['net']==net];cn=defaultdict(int)
            if not G:continue
            nodes=list(G);A=np.array(nodes)/20.
            for p in P:cn[p['comp']]+=0
            big=max(P,key=lambda p:sum(1 for r in q.pads if r['comp']==p['comp']),default=None)
            src=[nodes[int(np.argmin(np.hypot(*(A-(big['x'],big['y'])).T)))]] if big else [nodes[0]]
            D={s:0. for s in src};h=[(0.,s) for s in src]
            while True:
                while h:
                    d,u=heapq.heappop(h)
                    if d>D[u]:continue
                    for v,l in G[u]:
                        if d+l<D.get(v,1e9):D[v]=d+l;heapq.heappush(h,(d+l,v))
                rest=[n for n in nodes if n not in D]
                if not rest:break
                # jump across vias / pads to the closest unreached node
                R=np.array(rest)/20.;K=np.array(list(D));dd=np.array([D[tuple(k)] for k in K]);K=K/20.
                m=np.hypot(R[:,None,0]-K[None,:,0],R[:,None,1]-K[None,:,1]) if len(R)*len(K)<4e6 else None
                if m is None:break
                i,j=np.unravel_index(m.argmin(),m.shape);D[rest[i]]=dd[j]+m[i,j];h=[(D[rest[i]],rest[i])]
            L=max(D.values())
            for t in ts:
                if t[0]!=ly:continue
                d0,d1=D.get(key(t[2],t[3])),D.get(key(t[4],t[5]))
                if d0 is None or d1 is None:continue
                n=max(1,int(math.hypot(t[4]-t[2],t[5]-t[3])/.12));w=max(1,int(round(t[6]*S)))
                for k in range(n):
                    f0,f1=k/n,(k+1)/n;pt=lambda f:(int((t[2]+(t[4]-t[2])*f-mn[0])*S*8),int((H-(t[3]+(t[5]-t[3])*f-mn[1])*S)*8))
                    cv2.line(dm,pt(f0),pt(f1),float(d0+(d1-d0)*(f0+f1)/2)+1,w,cv2.LINE_8,3);cv2.line(am,pt(f0),pt(f1),int(40+(net*67)%215),w,cv2.LINE_8,3)
            out.append((nm,round(L,1)))
        cv2.imwrite(f'{od}/{side}_dist.png',np.clip(dm*200,0,65535).astype(np.uint16));cv2.imwrite(f'{od}/{side}_net.png',am);res[side]=out
    # components
    parts=[]
    for b in q.bodies:
        c=q.comps[b['_c']] if b['_c']<len(q.comps) else {};bot=b.get('BODYPROJECTION')=='1' or c.get('LAYER')=='BOTTOM'
        x,y=mm(b.get('MODEL.2D.X','0')),mm(b.get('MODEL.2D.Y','0'));dz=mm(b.get('MODEL.3D.DZ','0'))
        R3=rot('z',float(b.get('MODEL.2D.ROTATION',0)))@rot('z',float(b.get('MODEL.3D.ROTZ',0)))@rot('y',float(b.get('MODEL.3D.ROTY',0)))@rot('x',float(b.get('MODEL.3D.ROTX',0)))
        ms=[];col=int(b.get('BODYCOLOR3D','8421504'));cc=((col&255)/255,(col>>8&255)/255,(col>>16&255)/255)
        if b.get('MODEL.EMBED')=='TRUE' and b['MODELID'] in q.models:
            for cl,v,t in step_mesh(q.models[b['MODELID']][1]):ms.append((cl,v@R3.T+(0,0,dz),t))
        elif b.get('MODEL.MODELTYPE')=='2':
            r,h=mm(b['MODEL.CYLINDER.RADIUS']),mm(b['MODEL.CYLINDER.HEIGHT']);a=np.linspace(0,2*np.pi,49)[:-1];v=np.r_[np.c_[r*np.cos(a),r*np.sin(a),a*0-h/2],np.c_[r*np.cos(a),r*np.sin(a),a*0+h/2]];n=48
            t=[(i,(i+1)%n,n+(i+1)%n) for i in range(n)]+[(i,n+(i+1)%n,n+i) for i in range(n)]+[(n,n+i,n+i+1) for i in range(1,n-1)]+[(0,i+1,i) for i in range(1,n-1)]
            ms.append((cc,v@R3.T+(0,0,dz+h/2 if abs(float(b['MODEL.3D.ROTX']))<1 else dz),np.array(t)))
        elif b['_o'] is not None and len(b['_o'])>=3:
            o=b['_o'];o=o[:-1] if np.allclose(o[0],o[-1]) else o;z0,z1=mm(b.get('MODEL.EXTRUDED.MINZ',b['STANDOFFHEIGHT'])),mm(b.get('MODEL.EXTRUDED.MAXZ',b['OVERALLHEIGHT']));n=len(o)
            v=np.r_[np.c_[o-(x,y),np.full(n,z0)],np.c_[o-(x,y),np.full(n,z1)]];t=[(i,(i+1)%n,n+(i+1)%n) for i in range(n)]+[(i,n+(i+1)%n,n+i) for i in range(n)]+[(n,n+i,n+i+1) for i in range(1,n-1)]
            ms.append((cc,v,np.array(t)))
        if ms:parts.append(dict(ref=c.get('SOURCEDESIGNATOR','?'),x=x-(mn[0]+mx[0])/2,y=y-(mn[1]+mx[1])/2,bot=bot,meshes=ms))
    pickle.dump(dict(name=name,outline=q.outline-(mn+mx)/2,size=(mx-mn).tolist(),parts=parts,holes=[(p['x']-(mn[0]+mx[0])/2,p['y']-(mn[1]+mx[1])/2,p['hole']) for p in q.pads if p['hole']>2],nets=res),open(f'{od}/board.pkl','wb'))
    # a footprint without a 3D body leaves bare pads in the film, so say which
    have={p['ref'] for p in parts};pins=defaultdict(int)
    for p in q.pads:pins[p['comp']]+=1
    bare=sorted((c.get('SOURCEDESIGNATOR','?') for i,c in enumerate(q.comps) if pins[i]>1 and c.get('SOURCEDESIGNATOR','?') not in have))
    if bare:print('NO 3D BODY, model or approve as bare pads:',', '.join(bare))
    print(name,(W,H),'parts',len(parts),'signal nets',len(res['top']),'longest',sorted(res['top'],key=lambda t:-t[1])[:4])
if __name__=='__main__':
    if len(sys.argv)!=3:sys.exit('usage: python board_prep.py BOARD.PcbDoc OUT_FOLDER')
    run(sys.argv[1],sys.argv[2])
