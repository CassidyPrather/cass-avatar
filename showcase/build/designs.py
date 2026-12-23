"""The face variants: what each changes of head.BASE, its iris (irises.py) and the expression it is shown in."""
def star(x,z,s,r=0): return ('star',x,z,s*.82,s,r)
def oval(x,z,w,h,r=0): return ('oval',x,z,w,h,r)
V={}
V['A']=dict(name='The CC0 face, grown up a bit',face='smile',design=dict(
  cheek=.0018,  eye=(.0535,1.5775),eye_w=.0252,up=.0182,lo=.0172,up_shape=(3.0,.52),lo_shape=(2.6,.60),slant=-.0006,
  lash=(.0026,.0078,.0088),wing=(.0125,-40),lash_col=('#43210f','#8a5128'),crease=.0125,
  iris=(.0170,.0220),shines=(oval(-.0050,.0070,.0040,.0056,.3),oval(.0058,-.0088,.0022,.0026)),
  brow=(.0500,1.6200),brow_thick=.0026,brow_len=.0160,mouth_w=.0142,mouth_z=1.5225),
  iris=dict(top='#0f2350',mid='#1f57ad',low='#55b9f2',glow='#a8ecfb',pw=34,ph=96,rays=26,ring_w=20,style='ring',pupil='#2f6fd0'))
V['B']=dict(name='Soft and sleepy',face='soft',design=dict(
  cheek=.0030,eye=(.0525,1.5745),eye_w=.0268,up=.0168,lo=.0195,up_shape=(4.2,.42),lo_shape=(2.5,.60),slant=-.0012,
  lash=(.0022,.0056,.0070),wing=(.0080,-38),lash_col=('#5f3522','#b0744a'),crease=.0085,lid_shade=.0080,
  iris=(.0196,.0222),iris_at=(-.0006,-.0010),shines=(star(-.0010,.0098,.0072),oval(-.0130,-.0096,.0024,.0013,.9),oval(.0126,-.0100,.0026,.0013,-.8)),
  brow=(.0510,1.6135),brow_thick=.0022,brow_len=.0170,brow_arch=.0030,brow_tilt=.06,mouth_w=.0125,mouth_curve=.0026,blush=.5),
  iris=dict(top='#143a70',mid='#2f7cc6',low='#6fd0ea',glow='#d6fbf6',pupil='#15356c',pw=52,ph=72,py=262,ring_w=16,ring='#16386e',pupil_glow='#4aa6e0'))
V['C']=dict(name='Big puppy eyes',face='rest',design=dict(
  cheek=.0035,chin=-.0020,eye=(.0530,1.5745),eye_w=.0275,up=.0268,lo=.0200,up_shape=(2.3,.56),lo_shape=(2.4,.58),slant=.0004,
  lash=(.0016,.0050,.0056),wing=(.0040,5),spikes=((.86,48,.0055,.0044),),crease=.0080,
  iris=(.0222,.0262),iris_at=(-.0010,.0008),shines=(oval(-.0072,.0100,.0068,.0080,.4),oval(.0088,-.0112,.0040,.0046,.3),oval(.0030,-.0186,.0016,.0014),oval(.0104,.0060,.0018,.0020)),
  brow=(.0480,1.6275),brow_thick=.0042,brow_len=.0125,brow_arch=.0024,mouth_w=.0098,mouth_curve=.0030,mouth_z=1.5210,blush=.45),
  iris=dict(top='#0e1c4a',mid='#2450b8',low='#5aa7f5',glow='#c9f3ff',pw=88,ph=112,py=246,style='petal',ring_w=16))
V['D']=dict(name='Sharp and foxy',face='foxy',design=dict(
  jaw=.0035,chin=.0010,eye=(.0520,1.5790),eye_w=.0262,up=.0172,lo=.0128,up_shape=(2.6,.56),lo_shape=(2.2,.66),slant=.0060,skew=.10,
  lash=(.0010,.0052,.0074),wing=(.0125,30),spikes=((.74,52,.0070,.0044),),lash_col=('#2c120c','#7c3518'),crease=.0070,
  iris=(.0158,.0192),iris_at=(-.0012,.0014),shines=(oval(-.0050,.0062,.0034,.0050,.2),star(.0050,-.0066,.0044)),
  brow=(.0500,1.6145),brow_thick=.0040,brow_len=.0205,brow_arch=.0026,brow_tilt=-.22,mouth_w=.0158,mouth_curve=.0020,mouth_z=1.5220,blush=.25),
  iris=dict(top='#0b1c4c',mid='#1d5fc4',low='#48c6f0',glow='#b6fff2',pw=26,ph=112,rays=30,ring_w=26,pupil='#081030'))
V['E']=dict(name='Droopy and kind',face='gentle',design=dict(
  cheek=.0020,eye=(.0535,1.5750),eye_w=.0262,up=.0205,lo=.0178,up_shape=(2.5,.54),lo_shape=(2.8,.52),slant=-.0052,skew=-.05,
  lash=(.0016,.0044,.0064),wing=(.0085,-48),spikes=((.99,-8,.0060,.0040),),lash_col=('#532b1a','#a8683c'),crease=.0090,
  iris=(.0188,.0232),iris_at=(-.0010,-.0004),shines=(oval(-.0058,.0090,.0050,.0062,.4),oval(.0066,-.0100,.0030,.0030)),
  brow=(.0500,1.6180),brow_thick=.0034,brow_len=.0165,brow_tilt=.20,mouth_w=.0118,mouth_curve=.0036,blush=.50,mole=(.0610,1.5445)),
  iris=dict(top='#1d3470',mid='#3f7ed0',low='#86cdf5',glow='#e6fbff',pw=60,ph=82,rays=0,style='ring',ring_w=14,ring='#23407e',pupil='#1b2f6a'))
V['F']=dict(name='Doll',face='rest',design=dict(
  cheek=.0050,chin=-.0045,eye=(.0560,1.5680),eye_w=.0290,up=.0310,lo=.0190,up_shape=(2.8,.50),lo_shape=(2.8,.50),slant=0.0,
  lash=(.0030,.0062,.0062),wing=(.0030,-30),spikes=((.80,40,.0070,.0050),(.97,12,.0060,.0046)),crease=0,under=.6,
  iris=(.0225,.0290),iris_at=(-.0014,.0030),shines=(oval(-.0070,.0130,.0074,.0092,.35),oval(.0084,-.0120,.0034,.0040,.3)),
  brow=(.0480,1.6250),brow_thick=.0060,brow_len=.0075,brow_arch=.0008,mouth_w=.0078,mouth_curve=.0034,mouth_z=1.5190,nose_mark=0.0,nose=(1.5480,.0026),blush=.55,blush_at=(.0680,1.5400)),
  iris=dict(top='#101c50',mid='#2a4fb6',low='#7ab4ff',glow='#ffd9ec',pw=70,ph=100,py=240,ring_w=14,pupil='#0b1238'))
V['G']=dict(name='Inked sticker',face='inked',design=dict(
  eye=(.0535,1.5765),eye_w=.0258,up=.0222,lo=.0180,up_shape=(4.4,.42),lo_shape=(3.4,.46),slant=.0016,
  lash=(.0040,.0084,.0104),wing=(.0100,12),lash_col=('#1c0f1e','#1c0f1e'),crease=0,under=2.4,lid_shade=.0100,
  iris=(.0184,.0246),iris_at=(-.0010,.0012),shines=(oval(-.0066,.0092,.0062,.0072,0),oval(.0076,-.0118,.0030,.0030)),
  brow=(.0500,1.6215),brow_thick=.0064,brow_len=.0165,brow_arch=.0022,brow_col=('#3a1c1c','#3a1c1c'),mouth_w=.0140,lip_line=2.0,blush=.0),
  iris=dict(top='#142a6e',mid='#2e7fe0',low='#8fe3ff',pw=54,ph=80,style='flat',ring='#10102e',ring_w=30,pupil='#10102e'))
V['H']=dict(name='Freckled storybook',face='grin',design=dict(
  cheek=.0040,eye=(.0510,1.5785),eye_w=.0228,up=.0208,lo=.0158,up_shape=(2.2,.58),lo_shape=(2.2,.62),slant=.0010,
  lash=(.0008,.0030,.0036),wing=(.0040,20),spikes=((.52,66,.0060,.0030),(.76,48,.0074,.0034),(.95,28,.0076,.0036)),lash_col=('#4a2415','#8a4a22'),crease=.0060,
  iris=(.0166,.0198),iris_at=(-.0014,.0008),shines=(oval(-.0046,.0066,.0044,.0050,.3),oval(.0052,-.0070,.0018,.0020)),
  brow=(.0490,1.6200),brow_thick=.0056,brow_len=.0185,brow_arch=.0044,nose=(1.5620,.0072),nose_mark=1.5,freckles=34,mouth_w=.0165,mouth_curve=.0028,blush=.45),
  iris=dict(top='#1c4a72',mid='#2f8fc0',low='#6fd6d6',glow='#d8ffe6',pw=66,ph=76,rays=34,ring_w=18,ring='#17405f',pupil='#0e2236'))
# All of them a little larger in the eye than first drawn, and closer together.
for v in V.values():
    d=v['design']; k=1.07
    d['eye_w']*=k; d['up']*=k*1.02; d['lo']*=k; d['iris']=tuple(q*1.12 for q in d['iris']); d['eye']=(d['eye'][0]-.0024,d['eye'][1]-.0006)
    d['shines']=tuple((a,x*1.1,z*1.1,w*1.12,h*1.12,r) for a,x,z,w,h,r in d['shines'])
    d['brow']=(d['brow'][0]-.002,d['brow'][1]+.0006)
    d['blush']=d.get('blush',.42)*.8
