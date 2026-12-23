"""Iris pictures by style. svg(style) -> the atlas svg with the first cell redrawn."""
import pathlib

import numpy as np
SRC = (pathlib.Path(__file__).resolve().parents[1] / 'art/iris.svg').read_text()
i=SRC.index('<g clip-path="url(#c)">'); j=SRC.index('<g transform="translate(512 0)">')
def cell(top='#0f1f55',mid='#2a63c4',low='#6fd0f5',glow='#d2fbff',ring='#0d1a46',pupil='#0a1536',pw=62,ph=92,py=250,rays=0,ray_col='#bdf6ff',style='soft',ring_w=20,rim=0,pupil_glow=None,seed=1):
    d=f'<defs><linearGradient id="n1" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{top}"/><stop offset=".45" stop-color="{mid}"/><stop offset=".85" stop-color="{low}"/><stop offset="1" stop-color="{glow}"/></linearGradient><radialGradient id="n2" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{glow}" stop-opacity=".95"/><stop offset=".55" stop-color="{low}" stop-opacity=".55"/><stop offset="1" stop-color="{low}" stop-opacity="0"/></radialGradient><radialGradient id="n3" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{pupil}"/><stop offset=".72" stop-color="{pupil}"/><stop offset="1" stop-color="{pupil}" stop-opacity="0"/></radialGradient><filter id="b"><feGaussianBlur stdDeviation="9"/></filter></defs>'
    g='<g clip-path="url(#c)">'
    if style=='flat':
        g+=f'<rect width="512" height="512" fill="{mid}"/><path d="M0 0H512V236Q256 330 0 236Z" fill="{top}"/><path d="M70 372Q256 500 442 372Q400 500 256 505Q112 500 70 372Z" fill="{low}"/><ellipse cx="256" cy="{py}" rx="{pw}" ry="{ph}" fill="{pupil}"/>'
    else:
        g+=f'<rect width="512" height="512" fill="url(#n1)"/>'
        r=np.random.default_rng(seed)
        for k in range(rays):
            a=2*np.pi*(k+r.uniform(-.3,.3))/rays; r0=r.uniform(118,140); r1=r.uniform(175,212); 
            o=.15+.5*max(0,np.sin(a)); g+=f'<path d="M{256+r0*np.cos(a):.0f} {262+r0*np.sin(a):.0f}L{256+r1*np.cos(a):.0f} {262+r1*np.sin(a):.0f}" stroke="{ray_col}" stroke-width="{r.uniform(5,10):.0f}" stroke-linecap="round" opacity="{o:.2f}"/>'
        g+=f'<ellipse cx="256" cy="420" rx="205" ry="150" fill="url(#n2)"/>'
        if style=='ring': g+=f'<ellipse cx="256" cy="{py}" rx="{pw+44}" ry="{ph+44}" fill="none" stroke="{low}" stroke-width="16" opacity=".75"/>'
        if style=='petal':
            for a in range(8):
                g+=f'<ellipse cx="256" cy="{py+ph+52}" rx="26" ry="50" fill="{glow}" opacity="{.28+.4*(1+np.cos(a*np.pi/4))/2:.2f}" transform="rotate({a*45} 256 {py})"/>'
        g+=f'<ellipse cx="256" cy="{py}" rx="{pw*1.25}" ry="{ph*1.2}" fill="url(#n3)"/>'
        if pupil_glow: g+=f'<ellipse cx="256" cy="{py+ph*.42}" rx="{pw*.55}" ry="{ph*.45}" fill="{pupil_glow}" opacity=".6" filter="url(#b)"/>'
        g+=f'<path d="M0 0H512V150Q256 60 0 190Z" fill="{top}" opacity=".6" filter="url(#b)"/>'
    g+='</g>'
    g+=f'<circle cx="256" cy="256" r="{243-ring_w/2}" fill="none" stroke="{ring}" stroke-width="{ring_w}"/>'
    if rim: g+=f'<circle cx="256" cy="256" r="{243-ring_w-5}" fill="none" stroke="{low}" stroke-width="{rim}" opacity=".55"/>'
    return d+g
def svg(**k): return SRC[:i]+cell(**k)+'\n'+SRC[j:]
