# SPDX-License-Identifier: GPL-3.0-or-later
# From the SquidSat film (squidsat-showcase, film/tools).
# PcbDoc -> coloured STEP assembly (board with holes + every placed component body)
# python step_export.py BOARD.PcbDoc OUT.step "Title"   for fit checks and rendering, not fabrication
import sys,math,os,tempfile,hashlib,numpy as np
from pcb import Pcb,mm
from board_prep import rot
from OCP.gp import gp_Trsf,gp_Pnt,gp_Vec,gp_Ax2,gp_Dir
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon,BRepBuilderAPI_MakeFace
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism,BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Circ
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge,BRepBuilderAPI_MakeWire
from OCP.STEPCAFControl import STEPCAFControl_Reader,STEPCAFControl_Writer
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString as X
from OCP.XCAFDoc import XCAFDoc_DocumentTool,XCAFDoc_ColorType
from OCP.collections import Sequence_TDF_Label
from OCP.TDataStd import TDataStd_Name
from OCP.TopLoc import TopLoc_Location
from OCP.Quantity import Quantity_Color,Quantity_TOC_sRGB
from OCP.IFSelect import IFSelect_RetDone
def trsf(R,t):
    T=gp_Trsf();T.SetValues(*[float(v) for i in range(3) for v in(*R[i],t[i])]);return T
def go(path,out,title,T=1.6):
    q=Pcb(path);doc=TDocStd_Document(X('XmlXCAF'));st=XCAFDoc_DocumentTool.ShapeTool_s(doc.Main());ct=XCAFDoc_DocumentTool.ColorTool_s(doc.Main());root=st.NewShape();TDataStd_Name.Set_s(root,X(title))
    def color(l,c):ct.SetColor(l,Quantity_Color(*[float(v) for v in c],Quantity_TOC_sRGB),XCAFDoc_ColorType.XCAFDoc_ColorSurf)
    def wire(P,z):
        w=BRepBuilderAPI_MakePolygon();[w.Add(gp_Pnt(float(x),float(y),float(z))) for x,y in P];w.Close();return w.Wire()
    o=q.outline;o=o[:-1] if np.allclose(o[0],o[-1]) else o
    c0=(o.min(0)+o.max(0))/2;f=BRepBuilderAPI_MakeFace(wire(o-c0,0));n=0
    for h in q.holes if hasattr(q,'holes') else [(p['x'],p['y'],p['hole']) for p in q.pads if p.get('hole',0)>=.6]:
        x,y,d=h[:3];w=BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(float(x-c0[0]),float(y-c0[1]),0),gp_Dir(0,0,1)),float(d)/2)).Edge()).Wire();w.Reverse();f.Add(w);n+=1
    b=st.AddShape(BRepPrimAPI_MakePrism(f.Face(),gp_Vec(0,0,T)).Shape(),False);TDataStd_Name.Set_s(b,X('PCB'));color(b,(.16,.1,.36));st.AddComponent(root,b,TopLoc_Location())
    lib={};np_=0
    for a in q.bodies:
        c=q.comps[a['_c']] if a['_c']<len(q.comps) else {};bot=a.get('BODYPROJECTION')=='1' or c.get('LAYER')=='BOTTOM';ref=c.get('SOURCEDESIGNATOR') or 'body'
        x,y=mm(a.get('MODEL.2D.X','0')),mm(a.get('MODEL.2D.Y','0'));dz=mm(a.get('MODEL.3D.DZ','0'));B=np.diag([1.,-1,-1]) if bot else np.eye(3);z0=0. if bot else T;ins=[]
        col=int(a.get('BODYCOLOR3D','8421504'));cc=((col&255)/255,(col>>8&255)/255,(col>>16&255)/255)
        if a.get('MODEL.EMBED')=='TRUE' and a['MODELID'] in q.models:
            data=q.models[a['MODELID']][1];k=hashlib.md5(data).hexdigest()
            if k not in lib:
                fn=os.path.join(tempfile.gettempdir(),'altium-models','t.step');open(fn,'wb').write(data);L=Sequence_TDF_Label();st.GetFreeShapes(L);old={L.Value(i).Tag() for i in range(1,L.Length()+1)}
                r=STEPCAFControl_Reader();r.SetColorMode(True);r.SetNameMode(True)
                if r.ReadFile(fn)!=IFSelect_RetDone:continue
                r.Transfer(doc);L=Sequence_TDF_Label();st.GetFreeShapes(L);lib[k]=[L.Value(i) for i in range(1,L.Length()+1) if L.Value(i).Tag() not in old]
            R=rot('z',float(a.get('MODEL.2D.ROTATION',0)))@rot('z',float(a.get('MODEL.3D.ROTZ',0)))@rot('y',float(a.get('MODEL.3D.ROTY',0)))@rot('x',float(a.get('MODEL.3D.ROTX',0)));ins=lib[k];off=np.array([0,0,dz])
        elif a.get('MODEL.MODELTYPE')=='2':
            r_,h=mm(a['MODEL.CYLINDER.RADIUS']),mm(a['MODEL.CYLINDER.HEIGHT']);R=np.eye(3);off=np.array([0,0,dz]);l=st.AddShape(BRepPrimAPI_MakeCylinder(float(r_),float(h)).Shape(),False);color(l,cc);ins=[l]
        elif a['_o'] is not None and len(a['_o'])>=3:
            p=a['_o'];p=p[:-1] if np.allclose(p[0],p[-1]) else p;a0,a1=mm(a.get('MODEL.EXTRUDED.MINZ',a['STANDOFFHEIGHT'])),mm(a.get('MODEL.EXTRUDED.MAXZ',a['OVERALLHEIGHT']))
            if a1-a0<.01:continue
            try:l=st.AddShape(BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(wire(p-(x,y),a0)).Face(),gp_Vec(0,0,float(a1-a0))).Shape(),False)
            except Exception:continue
            color(l,cc);ins=[l];R=np.eye(3);off=np.zeros(3)
        for l in ins:
            k_=st.AddComponent(root,l,TopLoc_Location(trsf(B@R,B@off+(x-c0[0],y-c0[1],z0))));TDataStd_Name.Set_s(k_,X(str(ref)));np_+=1
    st.UpdateAssemblies()
    w=STEPCAFControl_Writer();w.SetColorMode(True);w.SetNameMode(True)
    # only the assembly root
    w.Transfer(root) if hasattr(w,'Transfer') else None
    os.makedirs(os.path.dirname(os.path.abspath(out)),exist_ok=True);s=w.Write(out);print(title,'holes',n,'bodies',np_,'of',len(q.bodies),round(os.path.getsize(out)/1e6,1),'MB',s)
if __name__=='__main__':
    if len(sys.argv)!=4:sys.exit('usage: python step_export.py BOARD.PcbDoc OUT.step "Title"')
    go(*sys.argv[1:4])
