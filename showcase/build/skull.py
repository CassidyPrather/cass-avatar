"""Makes skull.npy: the CC0 head (Akane, see CREDITS.md) as a table of distances from C, with its eyes, nose and neck opening filled over.

    blender -b --factory-startup ../blender/cass.blend --python build/old_face.py -- OLD.npz
    python3 build/skull.py OLD.npz
"""
import numpy as np, sys
from scipy.ndimage import gaussian_filter
import pathlib
a=np.load(sys.argv[1]); v=a['base']; t=a['tri']
C=np.array([0,-.02,1.60]); D=np.pi/180
az=np.linspace(0,np.pi,121); el=np.linspace(-90,90,181)*D
A,E=np.meshgrid(az,el,indexing='ij'); d=np.stack([np.sin(A)*np.cos(E),-np.cos(A)*np.cos(E),np.sin(E)],-1).reshape(-1,3)
p0,p1,p2=(v[t[:,k]]-C for k in range(3)); e1,e2=p1-p0,p2-p0
best=np.full(len(d),np.nan)
for i in range(0,len(d),2000):
    q=d[i:i+2000,None]; h=np.cross(q,e2[None]); det=(e1[None]*h).sum(-1); det=np.where(np.abs(det)<1e-14,np.nan,det)
    s=-p0[None]; u=(s*h).sum(-1)/det; qq=np.cross(s,e1[None]); w=(q*qq).sum(-1)/det; r=(e2[None]*qq).sum(-1)/det
    ok=(u>=-1e-6)&(w>=-1e-6)&(u+w<=1+1e-6)&(r>.03); r=np.where(ok,r,np.nan)
    with np.errstate(all='ignore'): best[i:i+2000]=np.nanmax(np.where(ok.any(1)[:,None],r,-1),1)
R=best.reshape(A.shape); R[R<0]=np.nan
P=C+R[...,None]*d.reshape(*A.shape,3)
X=np.abs(P[...,0]); Z=P[...,2]; f=A<80*D
# directions of the pieces to paint over: around the eye opening, the nose
xe=np.sin(A)*np.cos(E); 
ang=lambda x,z,y:(np.arctan2(x,-(y-C[1])),np.arctan2(z-C[2],np.hypot(x,y-C[1])))
ea,ee=ang(.0536,1.580,-.095); na,ne=ang(0,1.566,-.13)
eye=(((A-ea)/(21*D))**2+((E-ee)/(14.5*D))**2<1)
nose=(((A)/(6*D))**2+((E-ne)/(6.5*D))**2<1)
hole=np.isnan(R)|eye|nose
print('holes',np.isnan(R).sum(),eye.sum(),nose.sum())
# the top of the head and the neck opening: harmonic filling (sphere weights ignored; rows near the poles are held together)
F=np.where(hole,np.nanmean(R),R)
for _ in range(6000):
    G=np.pad(F,((1,1),(0,0)),mode='reflect'); H=np.pad(F,((0,0),(1,1)),mode='edge')
    F=np.where(hole,(G[2:]+G[:-2]+H[:,2:]+H[:,:-2])/4,F)
F[:,0]=F[:,0].mean(); F[:,-1]=F[:,-1].mean()
F=gaussian_filter(F,(2.6,3.2),mode=('reflect','nearest'))
print(np.nanmin(R),np.nanmax(R),F.min(),F.max())
for z in np.arange(1.49,1.70,.02):
    k=np.abs(C[2]+F*np.sin(E)-z)<.003; print(round(z,3),(F*np.sin(A)*np.cos(E))[k].max().round(4) if k.any() else None)
np.save(pathlib.Path(__file__).with_name('skull.npy'),F.astype(np.float32))
