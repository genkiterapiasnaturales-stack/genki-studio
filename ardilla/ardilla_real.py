"""
OJOS DE ARDILLA, versión realista: usa la placa de video (OpenGL 3.3).

    pip install pygame-ce numpy moderngl
    python ardilla_real.py

Necesita al lado ardilla.py y la carpeta texturas (escaneos CC0 de Poly Haven y
ambientCG, ver texturas/FUENTES.md). La tecla C cambia la calidad; si la compu
va lenta, el programa la baja solo.
"""
import math
import os
import random
import sys

import moderngl
import numpy as np
import pygame

import ardilla as base
from ardilla import L, OJO, Juego, corta, ruido

# (nombre, escala de imagen, pastos cerca, pastos lejos, sombras px, capas de pelo, muestras)
CALIDADES = [("baja", .55, 16000, 12000, 1024, 10, 2),
             ("media", .8, 38000, 26000, 2048, 18, 4),
             ("alta", 1.0, 70000, 46000, 3072, 28, 4)]
SOL = np.array([.52, .44, .73])
SOL = SOL / np.linalg.norm(SOL)
LEJOS = 62.0
CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "texturas")

# ───────────────────────────── Shaders ─────────────────────────────

COMUN = """#version 330 core
#define PI 3.14159265
uniform vec3 uSol; uniform vec2 uCam; uniform float uCz; uniform float uT;
float h21(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
float vn(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);
  return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+1.),f.x),f.y); }
float fbm(vec2 p){ float s=0.,a=.5; for(int i=0;i<5;i++){ s+=a*vn(p); p=p*2.03+17.1; a*=.5; } return s; }
"""

LUZ = """
uniform sampler2DShadow tSombra; uniform mat4 uLuz; uniform float uSombraPx;
const vec3 SOLC=vec3(1.,.80,.55)*6.2;
vec3 niebla(vec3 c, vec3 P){
  if(!(c.r>=0.&&c.g>=0.&&c.b>=0.&&c.r<500.)) c=vec3(.02);
  float d=length(P); vec3 v=P/max(d,1e-4);
  float f=1.-exp(-pow(d*.0155,1.35));
  float s=max(dot(v,uSol),0.);
  vec3 n=mix(vec3(.27,.37,.36),vec3(1.5,1.08,.60),.75*pow(s,5.)+.10);
  return mix(c,n,f);
}
float sombra(vec3 P, vec3 N){
  vec4 q=uLuz*vec4(P+N*.012,1.); vec3 s=q.xyz*.5+.5;
  float borde=max(abs(q.x),abs(q.y));
  float lejos=smoothstep(.42,.62,vn((P.xy+uCam)*.9));
  if(borde>.98||s.z>1.) return lejos;
  float a=h21(gl_FragCoord.xy)*6.283, r=0.;
  for(int i=0;i<10;i++){
    float t=sqrt((float(i)+.5)/10.), b=a+float(i)*2.39996;
    r+=texture(tSombra,vec3(s.xy+vec2(cos(b),sin(b))*t*2.6/uSombraPx,s.z-.0006));
  }
  return mix(r/10.,lejos,smoothstep(.8,.98,borde));
}
vec3 iluminar(vec3 alb, vec3 N, vec3 P, float rug, float trans, float ao, float som){
  vec3 V=-normalize(P), H=normalize(V+uSol);
  float nl=max(dot(N,uSol),0.), nh=max(dot(N,H),0.), nv=max(dot(N,V),0.);
  vec3 amb=mix(vec3(.17,.17,.08),vec3(.50,.64,.66),N.z*.5+.5)*ao;
  float pot=2./(rug*rug*rug*rug+.002);
  float esp=pow(nh,pot)*(pot+2.)/8.*mix(.04,1.,pow(1.-max(dot(V,H),0.),5.))*nl;
  float atras=trans*(max(dot(-N,uSol),0.)*.6+.7*pow(max(dot(-V,uSol),0.),4.));
  vec3 c=alb*(amb+SOLC*som*nl/PI*1.25)+SOLC*som*min(esp,4.)*.35;
  c+=pow(alb,vec3(.8))*vec3(1.,1.1,.45)*SOLC*som*atras*.42;
  c+=amb*pow(1.-nv,5.)*(1.-rug)*.35;
  return c;
}
vec3 relieve(vec3 N, vec3 P, vec2 dH){
  vec3 sx=dFdx(P), sy=dFdy(P); vec3 r1=cross(sy,N), r2=cross(N,sx);
  float det=dot(sx,r1); vec3 g=sign(det)*(dH.x*r1+dH.y*r2);
  vec3 m=abs(det)*N-g; float l=length(m); return l>1e-12? m/l : N;
}
"""

VS_OBJ = COMUN + """
uniform mat4 uVP; uniform mat4 uM; uniform float uViento; uniform float uTam;
in vec3 p; in vec3 n; in vec2 uv; in vec4 col; in vec4 i0; in vec4 i1;
out vec3 P; out vec3 N; out vec2 U; flat out vec4 C; out vec3 Q; flat out float S;
void main(){
  // i0: posición relativa y escala. i1: giro, semilla, radio horizontal, sin uso
  vec3 q=(uM*vec4(p,1.)).xyz, m=mat3(uM)*n;
  int id=int(col.a+.5);
  if(id==2){                       // hojas: la malla guarda centro y esquina
    q=p+(n)*uTam; m=normalize(vec3(p.xy,(p.z-6.5)*.8)+n*.35);
  }
  q*=vec3(i1.z,i1.z,1.)*i0.w;
  float c=cos(i1.x), s=sin(i1.x); mat2 R=mat2(c,s,-s,c);
  q.xy=R*q.xy; m.xy=R*m.xy;
  float g=sin(uT*1.4+i1.y*6.+q.z*.7)+.5*sin(uT*3.1+i1.y*9.+q.x*3.);
  q.xy+=uViento*g*vec2(.8,.6)*(id==2? .022 : .05*q.z);
  if(id==2) q.z+=.012*sin(uT*4.+p.x*9.+p.y*7.);
  P=q+i0.xyz; N=m; U=uv; C=col; Q=p; S=i1.y;
  gl_Position=uVP*vec4(P,1.);
}"""

FS_OBJ = COMUN + LUZ + """
in vec3 P; in vec3 N; in vec2 U; flat in vec4 C; in vec3 Q; flat in float S;
uniform sampler2D tSeca, tRoca, tCorteza, tHoja, tHelecho, tSuelo; uniform float uCuerpo; uniform float uSomCam;
layout(location=0) out vec4 o0; layout(location=1) out vec4 o1;
float cubre(float a){ return clamp((a-.45)/max(fwidth(a),.001)+.5,0.,1.); }
void main(){
  int id=int(C.a+.5); vec3 alb=C.rgb, n=dot(N,N)>1e-8? normalize(N) : vec3(0,0,1); float rug=.8,tr=0.,ao=1.,a=1.;
  vec3 V=-normalize(P);
  if(dot(n,V)<0.&&id!=2) n=-n;
  if(id==1){
    vec2 ub=U*vec2(.5,.56)+vec2(0.,fract(S*3.7)); vec4 t=texture(tCorteza,ub); t.rgb=pow(t.rgb,vec3(.8)); vec2 dH=vec2(dFdx(t.a),dFdy(t.a));
    alb=pow(t.rgb,vec3(2.2));
    float musgo=smoothstep(.45,.72,fbm(U*vec2(2.,1.3)+S*9.)+.28*smoothstep(1.1,0.,Q.z)+.13*n.y);
    alb=mix(alb,alb*vec3(.75,1.25,.45),musgo*.6);
    alb*=mix(.8,1.2,fract(S*7.));
    n=relieve(n,P,dH*.035); ao=mix(.3,1.,t.a)*mix(.45,1.,smoothstep(0.,.35,Q.z)); rug=.85;
  } else if(id==2){
    vec4 t=texture(tHoja,U); a=cubre(t.a); alb=pow(t.rgb,vec3(2.2));
    float s=fract(S*13.+C.r);
    alb*=mix(vec3(.75,.95,.7),vec3(1.35,1.12,.7),s); alb=mix(alb,alb.ggr*vec3(1.7,.95,.5),step(.93,C.g)*.7);
    tr=1.; rug=.55; ao=mix(.45,1.,C.b);
  } else if(id==3){                // bellota
    float cap=step(.0,Q.z-.083);
    if(cap>.5){ vec2 g=vec2(atan(Q.y,Q.x)*7.,Q.z*230.); g.x+=.5*mod(floor(g.y),2.);
      vec2 f=fract(g)-.5; float e=1.-dot(f,f)*2.6; alb=vec3(.20,.135,.07)*(.45+.75*e);
      n=relieve(n,P,vec2(dFdx(e),dFdy(e))*.0012); rug=.85; }
    else { float v=vn(vec2(atan(Q.y,Q.x)*16.,Q.z*14.));
      alb=mix(vec3(.23,.085,.018),vec3(.42,.19,.05),v)*mix(1.25,.8,smoothstep(.0,.08,Q.z)); rug=.33; }
  } else if(id==4){                // sombrero de hongo
    float h=clamp((Q.z-.66)/.32,0.,1.), v=fbm(vec2(U.x*14.,h*3.)+S*9.);
    alb=mix(vec3(.62,.115,.012),vec3(.46,.016,.010),smoothstep(.0,.45,h+v*.35-.12))*(.62+.7*v);
    float es=sin(U.x*6.283*64.)*smoothstep(.22,.0,h); n=relieve(n,P,vec2(dFdx(es),dFdy(es))*.0008);
    float mi=vn(Q.xy*90.)*.6+vn(Q.xy*210.)*.4; n=relieve(n,P,vec2(dFdx(mi),dFdy(mi))*.0006); rug=.30+.25*v; tr=.10;
  } else if(id==5){                // tela
    vec2 w=U*420.; float t=.5+.25*(sin(w.x)+sin(w.y)); float ar=fbm(vec2(U.x*5.+S,U.y*9.));
    n=relieve(n,P,vec2(dFdx(ar),dFdy(ar))*.035); alb*=.65+.3*t+.35*ar; rug=.95;
  } else if(id==6){ float fb=vn(vec2(U.x*110.,U.y*5.))*.6+vn(Q.xy*120.+Q.z*70.)*.4; alb*=.62+.62*fb; n=relieve(n,P,vec2(dFdx(fb),dFdy(fb))*.0015); ao=C.b<.215||C.r<.4? mix(.35,1.,smoothstep(0.,.3,Q.z)) : 1.; rug=.6; tr=.1;
  } else if(id==7){                // pétalo
    float ve=vn(vec2((U.x-.5)*34./(.35+U.y),U.y*2.5)), fi=vn(vec2(U.x*90.,U.y*7.));
    alb*=.62+.45*U.y; alb*=.74+.34*ve+.18*fi; alb*=1.-.25*smoothstep(.05,.0,abs(U.x-.5))*(1.-U.y);
    if(C.r>.55&&C.g<.1) alb=mix(vec3(.02,.008,.012),alb,smoothstep(.10,.30,U.y+.08*ve));
    if(C.g>C.r&&C.g>C.b) alb*=mix(1.3,1.,smoothstep(.0,.05,abs(U.x-.5)));
    n=relieve(n,P,vec2(dFdx(ve),dFdy(ve))*.0015); tr=.75; rug=.55;
  } else if(id==8){
    vec4 t=texture(tHelecho,U); a=cubre(t.a); alb=pow(t.rgb,vec3(2.2))*mix(vec3(.62,.66,.6),vec3(1.05,.85,.8),fract(S*5.)); tr=.6; rug=.6;
  } else if(id==9){                // ala de mariposa
    float d=length(U-.5)*2.; if(d>1.) discard;
    float b=smoothstep(.72,.8,d+.12*vn(U*14.)); alb=mix(alb,vec3(.02),b);
    alb=mix(alb,vec3(.8),b*step(.82,vn(U*20.))); tr=.7;
  } else if(id==10){               // piedra o tierra
    vec4 q=texture(tRoca,Q.xy*.6+Q.zz*.35+S); float k=q.a; n=relieve(n,P,vec2(dFdx(k),dFdy(k))*.05); if(C.r>.2){ alb=pow(q.rgb,vec3(2.2))*2.; }
    if(C.r<=.2) alb*=.5+k; rug=.9;
  } else if(id==11){               // hoja seca suelta
    float i=floor(fract(S*11.)*8.); vec2 q=vec2((mod(i,4.)+.5+(U.x-.5)*.58)/4.,(floor(i/4.)+U.y)/2.);
    vec4 t=texture(tSeca,q); a=1.; if(t.a<.5) discard; alb=pow(t.rgb,vec3(2.2))*mix(.6,1.15,fract(S*37.));
    float l=dot(t.rgb,vec3(.33)); n=relieve(n,P,vec2(dFdx(l),dFdy(l))*.004);
    tr=.6; rug=.7;
  } else if(id==13){               // centro de flor: botoncitos en espiral
    vec2 g=vec2(U.x*34.,U.y*20.); g.x+=.5*mod(floor(g.y),2.); vec2 f=fract(g)-.5; float e=1.-dot(f,f)*3.;
    alb*=.45+.75*max(e,0.); n=relieve(n,P,vec2(dFdx(e),dFdy(e))*.0012); rug=.7;
  } else if(id==14){               // láminas del hongo
    float e=abs(fract(U.x*90.)-.5)*2.; alb*=.35+.75*e; ao=.45+.4*e; n=relieve(n,P,vec2(dFdx(e),dFdy(e))*.004); tr=.35; rug=.8;
  } else if(id==12){ rug=.28; }    // brillante: nariz, uñas, bigotes
  if(a<.02) discard;
  float som=uCuerpo>.5? uSomCam : sombra(P,n);
  if(id==2) som*=mix(.35,1.,C.b);
  vec3 c=iluminar(alb,n,P,rug,tr,ao,som);
  if(uCuerpo<.5) c=niebla(c,P);
  o0=vec4(c,a); o1=vec4(uCuerpo>.5? .0045 : length(P)*.01,0,0,1);
}"""

FS_SOMBRA = COMUN + """
in vec3 P; in vec2 U; flat in vec4 C; uniform sampler2D tHoja, tHelecho;
void main(){ int id=int(C.a+.5);
  if(id==2&&texture(tHoja,U).a<.45) discard;
  if(id==8&&texture(tHelecho,U).a<.45) discard; }"""

VS_SUELO = COMUN + """
uniform mat4 uVP; in vec2 p; out vec3 P;
void main(){ P=vec3(p,-uCz); gl_Position=uVP*vec4(P,1.); }"""

FS_SUELO = COMUN + LUZ + """
in vec3 P; uniform sampler2D tSuelo, tMusgo, tMapa;
layout(location=0) out vec4 o0; layout(location=1) out vec4 o1;
void main(){
  vec2 w=P.xy+uCam; vec4 m=texture(tMapa,w/50.);
  vec4 a=texture(tSuelo,w/2.5), b=texture(tMusgo,w/1.25);
  vec4 a2=texture(tSuelo,mat2(.8,.6,-.6,.8)*w/3.7); a=mix(a,a2,smoothstep(.4,.6,vn(w*.7)));
  float k=clamp(m.b*1.5-.15-m.g*.9-m.r*1.3+(b.a-a.a)*.7,0.,1.); k=smoothstep(.15,.6,k);
  vec3 alb=pow(mix(a.rgb,b.rgb,k),vec3(2.2)); float h=mix(a.a,b.a,k);
  vec3 tierra=vec3(.20,.135,.08)*(.55+.8*vn(w*9.)*vn(w*70.)+.35*a.a);
  float sen=smoothstep(.25,.75,m.r+(.5-a.a)*.6); alb=mix(alb,tierra,sen);
  float d=length(P);
  h+=.35*vn(w*6.);
  vec3 n=relieve(vec3(0,0,1),P,vec2(dFdx(h),dFdy(h))*.022*exp(-d*.12));
  alb=mix(alb,vec3(.085,.12,.03),smoothstep(5.,16.,d)*(1.-m.r)*.65);
  float s=sombra(P,vec3(0,0,1));
  vec3 c=iluminar(alb,n,P,.9,0.,mix(.3,1.,clamp(h,0.,1.))*(1.-.35*m.g),s);
  o0=vec4(niebla(c,P),1.); o1=vec4(d*.01,0,0,1);
}"""

# Pasto: cada hoja es una tira curvada; la grilla acompaña a la ardilla
VS_PASTO = COMUN + """
uniform mat4 uVP; uniform float uLado; uniform float uAncho; uniform vec2 uRango; uniform sampler2D tMapa;
in vec2 v; in vec4 g; in vec4 h;
out vec3 P; out vec3 N; out vec2 U; flat out vec2 T;
void main(){
  vec2 r=mod(g.xy-uCam+uLado*.5,uLado)-uLado*.5, w=r+uCam;
  vec4 m=textureLod(tMapa,w/50.,0.); float d=length(r);
  float mata=smoothstep(.42,.72,vn(w*2.3)*.65+vn(w*.55)*.45);
  float alto=mix(.035,.21,mata*g.z)*(.55+.75*h.x);
  alto*=clamp(1.-m.r*1.7,0.,1.)*mix(1.,.38,m.g)*step(h.y,.25+m.b+mata*.5);
  alto*=smoothstep(uRango.x,uRango.x+.18+uRango.x*.3,d)*(1.-smoothstep(uRango.y*.72,uRango.y,d));
  float t=v.y, a=g.w*6.283; vec2 dir=vec2(cos(a),sin(a));
  float viento=(vn(w*.8+uT*.7)-.5)*.7+.12*sin(uT*4.+g.w*40.);
  float curva=(.25+.8*h.z+viento)*alto;
  vec3 q=vec3(dir*curva*t*t, alto*(t-.28*h.z*t*t));
  vec3 tan_=normalize(vec3(dir*2.*curva*t,alto*(1.-.56*h.z*t))+vec3(0,0,1e-5));
  vec3 lado=vec3(-dir.y,dir.x,0.);
  q+=lado*v.x*uAncho*(.6+.8*h.w)*(1.-pow(t,1.8));
  P=q+vec3(r,-uCz); N=normalize(cross(lado,tan_)+lado*v.x*.55);
  U=vec2(v.x,t); T=vec2(h.y,m.g); gl_Position=alto<.004? vec4(2,2,2,1) : uVP*vec4(P,1.);
}"""

FS_PASTO = COMUN + LUZ + """
in vec3 P; in vec3 N; in vec2 U; flat in vec2 T; uniform sampler2D tHierba;
layout(location=0) out vec4 o0; layout(location=1) out vec4 o1;
void main(){
  vec3 n=normalize(N); if(dot(n,P)>0.) n=-n;
  float r=fract(T.x*31.);
  vec3 alb=mix(vec3(.035,.075,.012),mix(vec3(.10,.19,.025),vec3(.19,.24,.045),r),U.y);
  alb=mix(alb,vec3(.34,.26,.10),step(.9,fract(T.x*57.))*.8);
  alb*=1.-.28*smoothstep(.25,.0,abs(U.x)); alb*=.93+.12*sin(U.x*26.);
  vec3 bt=texture(tHierba,vec2((floor(fract(T.x*17.)*4.)+.5+U.x*.44)/4.,1.-U.y*.95)).rgb; alb*=clamp(pow(bt,vec3(2.2))*vec3(9.,5.5,14.),.35,2.2);
  float s=sombra(P,vec3(0,0,1));
  vec3 c=iluminar(alb,normalize(n+vec3(0,0,.55)),P,.5,.9*U.y+.1,mix(.22,1.,U.y),s);
  o0=vec4(niebla(c,P),1.); o1=vec4(length(P)*.01,0,0,1);
}"""

# Pelaje: capas concéntricas donde cada pelo ocupa una celda y se afina
VS_PELO = COMUN + """
uniform mat4 uVP; uniform mat4 uM; uniform float uCapas; uniform float uLargo;
in vec3 p; in vec3 n; in vec2 uv; in vec4 col;
out vec3 P; out vec3 N; out vec2 U; out float K; flat out vec3 C;
void main(){ K=(float(gl_InstanceID)+.5)/uCapas;
  vec3 m=normalize(mat3(uM)*n), q=(uM*vec4(p,1.)).xyz;
  vec3 peinado=vec3(0.,-.75,-.35)+.12*vec3(sin(uT*3.),0.,cos(uT*2.3));
  float l=uLargo*col.a; q+=m*l*K+peinado*l*K*K*.9;
  P=q; N=m; U=uv; C=col.rgb; gl_Position=uVP*vec4(q,1.); }"""

FS_PELO = COMUN + LUZ + """
in vec3 P; in vec3 N; in vec2 U; in float K; flat in vec3 C; uniform float uSomCam;
layout(location=0) out vec4 o0; layout(location=1) out vec4 o1;
void main(){
  vec2 g=U*330.; g.x+=.5*mod(floor(g.y),2.); vec2 c=floor(g), f=fract(g)-.5;
  f+=(vec2(h21(c),h21(c+7.))-.5)*.5; float largo=.45+.55*h21(c+3.);
  if(K>.05){ if(K>largo||length(f)>.56*(1.-K/largo)+.06) discard; }
  float tono=h21(c+11.); vec3 alb=C*mix(.5,1.25,tono);
  float banda=smoothstep(.45,.6,K)*smoothstep(.9,.75,K); alb=mix(alb,vec3(.55,.36,.17),banda*.45);
  alb=mix(alb,vec3(.03,.02,.015),step(.86,tono)*K*.8);
  vec3 n=normalize(N+.35*vec3(tono-.5,h21(c+5.)-.5,0.));
  vec3 r=iluminar(alb,n,P,.6,.35*K,mix(.22,1.,K),uSomCam);
  o0=vec4(r,1.); o1=vec4(.0045,0,0,1);
}"""

VS_PLENO = "#version 330 core\nin vec2 p; out vec2 X; void main(){ X=p*.5+.5; gl_Position=vec4(p,.999999,1.); }"

FS_CIELO = COMUN + LUZ + """
in vec2 X; uniform mat4 uInv; layout(location=0) out vec4 o0; layout(location=1) out vec4 o1;
void main(){
  vec4 q=uInv*vec4(X*2.-1.,1.,1.); vec3 v=normalize(q.xyz/q.w); float e=max(v.z,0.);
  vec3 c=mix(vec3(.62,.78,.88),vec3(.10,.26,.62),pow(e,.55))*1.35;
  vec2 u=v.xy/(e+.18)*1.4+uT*.006; float n=fbm(u*1.6), n2=fbm(u*1.6+uSol.xy*.12);
  float k=smoothstep(.46,.72,n); c=mix(c,vec3(1.75,1.68,1.58)*(1.-.9*max(n2-.45,0.)),k*smoothstep(.0,.2,e));
  float s=max(dot(v,uSol),0.); c+=SOLC*(.10*pow(s,8.)+.45*pow(s,120.)+30.*smoothstep(.9994,.9998,s))*(1.-k*.6);
  float bosque=.05+.075*fbm(vec2(atan(v.y,v.x)*14.,1.))+.02*fbm(vec2(atan(v.y,v.x)*90.,4.));
  vec3 fondo=mix(vec3(.27,.37,.36),vec3(1.5,1.08,.60),.75*pow(s,5.)+.10);
  c=mix(c,fondo,1.-smoothstep(bosque,bosque+.16,v.z));
  o0=vec4(c,1.); o1=vec4(1.,0,0,1);
}"""

VS_MOTA = COMUN + """
uniform mat4 uVP; uniform mat3 uEjes; in vec2 v; in vec4 i0; in vec4 i1; out vec2 U; flat out vec4 K; flat out vec3 P;
void main(){ P=i0.xyz; U=v; K=i1; gl_Position=uVP*vec4(P+(uEjes[0]*v.x+uEjes[1]*v.y)*i0.w,1.); }"""

FS_MOTA = COMUN + LUZ + """
in vec2 U; flat in vec4 K; flat in vec3 P; layout(location=0) out vec4 o0; layout(location=1) out vec4 o1;
void main(){ float a=exp(-dot(U,U)*4.)-.02; if(a<0.) discard;
  float s=K.w>.5? 1. : sombra(P,vec3(0,0,1))*(.25+2.*pow(max(dot(normalize(P),uSol),0.),3.));
  o0=vec4(K.rgb*a*s,0.); o1=vec4(0.); }"""

FS_BRILLO = """#version 330 core
in vec2 X; uniform sampler2D tA; uniform vec2 uPaso; uniform float uPrimero; out vec4 o;
void main(){ vec3 c=vec3(0); float w=0.;
  for(int i=-5;i<=5;i++){ float g=exp(-float(i*i)/10.); vec3 s=min(texture(tA,X+uPaso*float(i)).rgb,vec3(12.));
    if(uPrimero>.5) s*=smoothstep(1.,2.6,max(s.r,max(s.g,s.b))); c+=s*g; w+=g; }
  o=vec4(c/w,1.); }"""

FS_RAYOS = """#version 330 core
in vec2 X; uniform sampler2D tA, tB; uniform vec3 uSolP; out vec4 o;
float r(vec2 p){ return fract(sin(dot(p,vec2(12.9,78.2)))*43758.5); }
void main(){ if(uSolP.z<=0.){ o=vec4(0); return; }
  vec2 d=(uSolP.xy-X); d*=min(1.,.75/max(length(d),1e-3)); d/=36.; vec2 p=X+d*r(gl_FragCoord.xy); float s=0.,w=1.;
  for(int i=0;i<36;i++){ if(p.x>=0.&&p.y>=0.&&p.x<=1.&&p.y<=1.) s+=smoothstep(.35,.9,texture(tB,p).r)*min(texture(tA,p).g,3.)*w; w*=.965; p+=d; }
  o=vec4(vec3(1.,.8,.5)*s/36.*uSolP.z,1.); }"""

FS_FINAL = """#version 330 core
in vec2 X; uniform sampler2D tA, tB, tBrillo, tRayos; uniform vec2 uPx; uniform float uDicro, uT, uFoco; out vec4 o;
float h(vec2 p){ return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453); }
vec3 aces(vec3 x){ return clamp(x*(2.51*x+.03)/(x*(2.43*x+.59)+.14),0.,1.); }
void main(){
  // Profundidad de campo: se desenfoca apenas lo pegado al hocico y lo lejano
  float z=texture(tB,X).r*100.; float cc=clamp(abs(1./max(z,.05)-1./uFoco)*.55-.12,0.,2.6);
  if(z>uFoco) cc=min(cc,1.1);
  vec3 c=texture(tA,X).rgb; float w=1.;
  if(cc>.25) for(int i=0;i<14;i++){ float a=float(i)*2.39996, r=sqrt((float(i)+.5)/14.)*cc*2.2;
    vec2 q=X+vec2(cos(a),sin(a))*r*uPx; float zq=texture(tB,q).r*100.; float k=zq<z*.6? .15 : 1.;
    c+=min(texture(tA,q).rgb,vec3(8.))*k; w+=k; }
  c/=w;
  c+=texture(tBrillo,X).rgb*.16+texture(tRayos,X).rgb*.42;
  c*=.80; c=aces(c);
  c=mix(vec3(dot(c,vec3(.21,.72,.07))),c,1.10);
  float dic=dot(c,vec3(.11238,.88762,0.)); c=mix(c,vec3(dic,dic,c.b),uDicro);
  c=pow(c,vec3(1./2.2)); vec2 q=X-.5; c*=1.-.55*dot(q,q)*1.3;
  o=vec4(c+(h(X+fract(uT))-.5)*.018,1.);
}"""

FS_CAPA = """#version 330 core
in vec2 X; uniform sampler2D tA; out vec4 o; void main(){ o=texture(tA,vec2(X.x,1.-X.y)); }"""


# ───────────────────────────── Mallas ─────────────────────────────

class Malla:
    """Junta piezas con el formato: posición, normal, uv, color + material."""

    def __init__(self):
        self.v, self.i, self.n = [], [], 0

    def sumar(self, p, n, uv, col, idx):
        p = np.asarray(p, np.float32).reshape(-1, 3)
        col = np.broadcast_to(np.asarray(col, np.float32), (len(p), 4))
        self.v.append(np.hstack([p, np.asarray(n, np.float32).reshape(-1, 3),
                                 np.asarray(uv, np.float32).reshape(-1, 2), col]))
        self.i.append(np.asarray(idx, np.int32).ravel() + self.n)
        self.n += len(p)
        return self

    def grilla(self, P, col, uv=None, cerrado=True):
        """P: (anillos, lados, 3). Calcula normales suaves."""
        P = np.asarray(P, float)
        a, b = P.shape[:2]
        du = np.gradient(P, axis=0)
        if cerrado:                      # el último lado repite el primero
            dv = np.empty_like(P)
            dv[:, 1:-1] = P[:, 2:] - P[:, :-2]
            dv[:, 0] = dv[:, -1] = P[:, 1] - P[:, -2]
        else:
            dv = np.gradient(P, axis=1)
        N = np.cross(dv, du)
        N /= np.linalg.norm(N, axis=2, keepdims=True) + 1e-9
        if cerrado:                      # que apunten hacia afuera
            if ((P - P.mean(axis=1, keepdims=True)) * N).sum() < 0:
                N = -N
        if uv is None:
            V, U = np.meshgrid(np.linspace(0, 1, a), np.linspace(0, 1, b), indexing="ij")
            uv = np.stack([U, V], 2)
        k = (np.arange(a - 1)[:, None] * b + np.arange(b - 1)[None]).ravel()
        idx = np.stack([k, k + 1, k + b, k + 1, k + b + 1, k + b], 1)
        return self.sumar(P, N, uv, col, idx)

    def tubo(self, puntos, radios, col, lados=12, uv=(1, 1), aplasta=1.0):
        c = np.asarray(puntos, float)
        r = np.asarray(radios, float)
        t = np.gradient(c, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
        ref = np.array([1., 0, 0]) if abs(t[0][0]) < .8 else np.array([0, 1., 0])
        x = np.cross(t, ref)
        x /= np.linalg.norm(x, axis=1, keepdims=True) + 1e-9
        y = np.cross(t, x)
        a = np.linspace(0, 2 * np.pi, lados + 1)
        P = (c[:, None] + r[:, None, None] * (np.cos(a)[None, :, None] * x[:, None]
                                             + aplasta * np.sin(a)[None, :, None] * y[:, None]))
        largo = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
        V, U = np.meshgrid(largo * uv[1], a / (2 * np.pi) * uv[0], indexing="ij")
        return self.grilla(P, col, np.stack([U, V], 2))

    def elipse(self, c, r, col, na=16, nb=20, uv=(1, 1)):
        a = np.linspace(.02, np.pi - .02, na)
        b = np.linspace(0, 2 * np.pi, nb + 1)
        A, B = np.meshgrid(a, b, indexing="ij")
        P = np.stack([np.sin(A) * np.cos(B), np.sin(A) * np.sin(B), np.cos(A)], 2) * r + c
        return self.grilla(P, col, np.stack([B / 6.283 * uv[0], A / 3.1416 * uv[1]], 2))

    def torno(self, perfil, col, lados=24):
        p = np.asarray(perfil, float)
        b = np.linspace(0, 2 * np.pi, lados + 1)
        P = np.stack([p[:, :1] * np.cos(b), p[:, :1] * np.sin(b),
                      np.repeat(p[:, 1:], lados + 1, 1)], 2)
        return self.grilla(P, col)

    def datos(self):
        return np.vstack(self.v).astype("f4"), np.concatenate(self.i).astype("i4")


def arbol(semilla):
    """Tronco recto hasta donde se trepa, ramas y racimos de hojas."""
    r = random.Random(semilla)
    m = Malla()
    alto = 12.0
    zs = np.r_[0, .06, .14, .25, .4, .7, np.linspace(1.2, alto, 22)]
    cx = np.where(zs > 6.5, (zs - 6.5) ** 2 * .018 * r.uniform(-1, 1), 0)
    cy = np.where(zs > 6.5, (zs - 6.5) ** 2 * .018 * r.uniform(-1, 1), 0)
    rad = np.where(zs < 7, 1 - .022 * zs, .846 * np.clip((alto + .4 - zs) / 5.4, .03, 1))
    b = np.linspace(0, 2 * np.pi, 41)
    pie = np.exp(-zs / .17)[:, None]
    raiz = .10 + .22 * np.clip(np.sin(b * 5 + r.uniform(0, 6)) + .4 * np.sin(b * 3 + 1), 0, 2)
    onda = .035 * np.sin(b * 3 + zs[:, None] * .8) + .025 * np.sin(b * 7 - zs[:, None] * 1.3)
    R = rad[:, None] * (1 + pie * raiz + onda)
    # El radio horizontal se escala por árbol; el tronco mide 1 y las ramas lo compensan
    P = np.stack([cx[:, None] * 2.8 + R * np.cos(b), cy[:, None] * 2.8 + R * np.sin(b),
                  np.repeat(zs[:, None], 41, 1)], 2)
    V, U = np.meshgrid(zs * .8, b / (2 * np.pi) * 2, indexing="ij")
    m.grilla(P, (.2, .15, .1, 1), np.stack([U, V], 2))
    copa = Malla()
    centros = []
    ramas = Malla()
    for i in range(17):
        z = 4.7 + i * .42 + r.uniform(-.15, .15)
        a = i * 2.4 + r.uniform(-.4, .4)
        largo = r.uniform(2.1, 3.3) * (1 - .55 * max(0, (z - 6.5) / 6))
        s = np.linspace(0, 1, 8)
        ox, oy = np.interp(z, zs, cx), np.interp(z, zs, cy)
        tor = a + np.cumsum([r.uniform(-.16, .16) for _ in s])
        pts = np.stack([ox + np.cumsum(np.cos(tor)) * largo / 8,
                        oy + np.cumsum(np.sin(tor)) * largo / 8,
                        z + largo * (.25 * s + .3 * s * s)], 1)
        pts[0] = (ox, oy, z)
        ramas.tubo(pts, .085 * (1 - .85 * s) * (1.2 - z / 20), (.2, .15, .1, 1), 8, (1, .8))
        for q in range(9):
            k = r.randrange(2, 8)
            aa = tor[k] + r.uniform(-1.5, 1.5)
            l2 = r.uniform(.5, 1.25)
            p0 = pts[k]
            p1 = p0 + np.array([math.cos(aa) * l2, math.sin(aa) * l2, r.uniform(-.1, .6)])
            ramas.tubo(np.linspace(p0, p1, 4), [.022, .016, .01, .004], (.2, .15, .1, 1), 5, (.4, .8))
            for _ in range(10):
                c = p0 + (p1 - p0) * r.uniform(.25, 1.15)
                centros.append(c + np.array([r.gauss(0, .16) for _ in range(3)]))
    r.shuffle(centros)               # así un prefijo sirve de versión lejana
    for c in centros:
        n = np.array([r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1) + 1.1])
        n /= np.linalg.norm(n)
        x = np.cross(n, [r.gauss(0, 1), r.gauss(0, 1), .3])
        x /= np.linalg.norm(x)
        y = np.cross(n, x)
        t = r.uniform(.24, .40)
        esq = [(-x - y) * t, (x - y) * t, (x + y) * t, (-x + y) * t]
        fuera = min(1, .25 + (math.hypot(c[0], c[1]) / 3.2) * .6 + max(0, c[2] - 7) * .09)
        copa.sumar([c] * 4, esq, [(0, 0), (1, 0), (1, 1), (0, 1)],
                   (r.random(), r.random(), fuera, 2), [0, 1, 2, 0, 2, 3])
    return m, ramas, copa


def malla_bellota():
    m = Malla()
    m.torno([(.001, 0), (.006, .002), (.022, .012), (.036, .035), (.041, .06), (.039, .084)],
            (.4, .2, .05, 3))
    m.torno([(.046, .0835), (.050, .092), (.046, .106), (.032, .118), (.012, .124), (.007, .128),
             (.006, .142), (.001, .144)], (.2, .1, .05, 3))
    return m


def malla_hongo():
    """Amanita muscaria: láminas, anillo caído y verrugas en relieve."""
    g, m = np.random.default_rng(8), Malla()
    b = np.linspace(0, 2 * np.pi, 73)

    def giro(perfil, col, onda=0.0, cae=0.0):
        p = np.asarray(perfil, float)
        w = np.sin(b * 3 + 1) * .6 + np.sin(b * 7) * .3 + np.sin(b * 13 + 2) * .2
        t = np.linspace(0, 1, len(p))[:, None]
        R = p[:, :1] * (1 + onda * w * t)
        Z = p[:, 1:] - cae * t * (.5 + .5 * np.sin(b * 5))
        m.grilla(np.stack([R * np.cos(b), R * np.sin(b), Z + 0 * R], 2), col)
    crema = (.42, .37, .26)
    giro([(.02, 0), (.13, .015), (.155, .07), (.14, .12), (.118, .125), (.122, .15), (.105, .165),
          (.098, .3), (.088, .5), (.08, .74)], (*crema, 6), .03)
    giro([(.082, .60), (.12, .585), (.165, .545), (.18, .50), (.172, .495), (.12, .57), (.08, .58)],
         (.50, .45, .32, 6), .07, .035)
    giro([(.08, .74), (.18, .70), (.32, .665), (.43, .66), (.462, .672)], (.46, .41, .30, 14))
    a = np.linspace(0, np.pi / 2, 22)
    cap = np.stack([.475 * np.cos(a) ** .82, .675 + .305 * np.sin(a) ** 1.05], 1)
    giro(np.vstack([[(.462, .665), (.474, .668)], cap[:-1], [(.001, .98)]]), (.5, .02, .01, 4), .0)
    for i in range(70):                  # verrugas repartidas en espiral
        t = (i + .5) / 70
        an, f = i * 2.39996 + g.normal(0, .12), math.acos(1 - t * .93)
        an2 = math.pi / 2 - f
        rr, z = .475 * math.cos(an2) ** .82, .675 + .305 * math.sin(an2) ** 1.05
        k = g.uniform(.010, .025) * (1.15 - .45 * t)
        A, B = np.meshgrid(np.linspace(.05, 3.09, 7), np.linspace(0, 2 * np.pi, 10), indexing="ij")
        q = 1 + .22 * np.sin(B * 3 + g.uniform(0, 6)) + .12 * np.sin(B * 5 + A * 3)
        E = np.stack([np.sin(A) * np.cos(B) * q, np.sin(A) * np.sin(B) * q, .5 * np.cos(A)], 2) * k
        n = np.array([math.cos(an) * math.cos(an2 * .9), math.sin(an) * math.cos(an2 * .9), math.sin(an2 * .9) + .15])
        n /= np.linalg.norm(n)
        x = np.cross(n, [0, .1, 1])
        x /= np.linalg.norm(x)
        E = E @ np.array([x, np.cross(n, x), n])
        m.grilla(E + (rr * math.cos(an), rr * math.sin(an), z), (.58, .52, .38, 6))
    return m


def malla_flor(tipo):
    """Amapola (roja), hepática (azul) o margarita (blanca)."""
    g, m = np.random.default_rng(len(tipo)), Malla()
    s = np.linspace(0, 1, 10)
    m.tubo(np.stack([.06 * np.sin(s * 2.2), .02 * np.sin(s * 4), s * .92], 1), .0095 - .002 * s,
           (.075, .14, .03, 0), 8)
    q = np.array([.06 * math.sin(2.2), .02 * math.sin(4), .92])
    if tipo == "roja":                   # largo, ancho, pétalos por capa, capas, copa, arruga
        c, largo, an, n, capas, copa, arr = (.60, .025, .012), .19, .145, 3, 2, .115, .017
    elif tipo == "azul":
        c, largo, an, n, capas, copa, arr = (.13, .13, .62), .15, .058, 8, 1, .045, .004
    else:
        c, largo, an, n, capas, copa, arr = (.66, .65, .60), .17, .021, 21, 1, .012, .003
    for capa in range(capas):
        for i in range(n):
            a = (i + capa * .5) * 2 * math.pi / n + g.normal(0, .05)
            T, W = np.meshgrid(np.linspace(0, 1, 13), np.linspace(-1, 1, 11), indexing="ij")
            if tipo == "roja":
                w = an * np.clip(np.sin(np.pi * (.08 + .74 * T)), 0, 1) ** .7
            else:
                w = an * np.clip(np.sin(np.pi * (.12 + .82 * T)), 0, 1) ** .5
            l = largo * g.uniform(.9, 1.06)
            f = g.uniform(0, 6)
            rr = .012 + l * T * (1 - .16 * W * W * T)
            z = (copa * T ** 1.5 * g.uniform(.75, 1.2) + (.25 if tipo == "roja" else .5) * w * W * W
                 + arr * T * T * (np.sin(W * 7 + f) + .6 * np.sin(W * 13 + T * 5 + f)) - .03 * T ** 4
                 + .004 * capa)
            P = np.stack([rr * math.cos(a) - W * w * math.sin(a),
                          rr * math.sin(a) + W * w * math.cos(a), z], 2) + q
            m.grilla(P, (*c, 7), np.stack([W * .5 + .5, T], 2), False)
    m.elipse(q + [0, 0, -.012], (.040, .040, .024) if tipo == "blanca" else (.02, .02, .018),
             (.07, .13, .03, 5), 10, 18)      # cáliz
    if tipo == "blanca":
        m.elipse(q + [0, 0, .012], (.047, .047, .024), (.58, .33, .02, 13), 14, 24)
    else:
        m.elipse(q + [0, 0, .022], (.021, .021, .026), (.10, .14, .04, 13), 10, 14)
        for i in range(44):              # estambres
            a, l = i * 2.4, g.uniform(.03, .052)
            d = np.array([math.cos(a) * .8, math.sin(a) * .8, 1.0]) * l
            polen = (.03, .015, .03) if tipo == "roja" else (.55, .55, .6)
            p0 = q + np.array([math.cos(a), math.sin(a), 0]) * .014
            m.tubo([p0, p0 + d * .6, p0 + d], [.0011, .0009, .0008], (*polen, 0), 4)
            m.elipse(p0 + d, (.0032, .0032, .0046), (*polen, 0), 5, 6)
    for i in range(5):                   # hojas del tallo, más grandes abajo
        a, z0 = i * 2.4, .04 + .11 * i
        T, W = np.meshgrid(np.linspace(0, 1, 11), np.linspace(-1, 1, 7), indexing="ij")
        e = 1 - i * .13
        w = .040 * e * np.sin(np.pi * np.clip(T, .02, .985)) ** .8 * (1 + .22 * np.sin(T * 26))
        rr = .27 * e * T
        P = np.stack([rr * math.cos(a) - W * w * math.sin(a), rr * math.sin(a) + W * w * math.cos(a),
                      z0 + e * (.17 * T - .2 * T * T) + .35 * w * np.abs(W)], 2)
        m.grilla(P, (.075, .15, .035, 7), np.stack([W * .5 + .5, T], 2), False)
    return m


def malla_helecho(semilla):
    r, m = random.Random(semilla), Malla()
    for i in range(11):
        a, l, al = i * 2.4 + r.uniform(-.3, .3), r.uniform(.75, 1.05), r.uniform(.5, .95)
        T, W = np.meshgrid(np.linspace(0, 1, 10), np.linspace(-1, 1, 5), indexing="ij")
        rr, an = l * (T * .95), .17 * l
        z = al * (1.75 * T - 1.35 * T * T) + .03 * np.abs(W) * -1
        P = np.stack([rr * math.cos(a) - W * an * math.sin(a), rr * math.sin(a) + W * an * math.cos(a), z], 2)
        m.grilla(P, (.1, .2, .03, 8), np.stack([W * .5 + .5, T], 2), False)
    return m


def malla_piedra(semilla):
    g, m = np.random.default_rng(semilla), Malla()
    A, B = np.meshgrid(np.linspace(.01, np.pi - .01, 14), np.linspace(0, 2 * np.pi, 21), indexing="ij")
    D = np.stack([np.sin(A) * np.cos(B), np.sin(A) * np.sin(B), np.cos(A)], 2)
    f = np.ones_like(A)
    for _ in range(9):
        k = g.normal(size=3)
        f += .07 * np.sin((D @ k) * 2.2 + g.uniform(0, 6))
        k /= np.linalg.norm(k)
        f = np.minimum(f, 1.02 / np.maximum(D @ k, .2) * .9)
    return m.grilla(D * f[..., None] * (.5, .38, .27) + (0, 0, .1), (.23, .22, .2, 10),
                    np.stack([B / 6.283, A / 3.14], 2))


def partes_humano():
    """Segmentos de 1 m a lo largo de -z, para articular con matrices."""
    jean, camp, piel, cuero = (.055, .085, .17, 5), (.30, .045, .035, 5), (.55, .32, .22, 6), (.13, .065, .03, 5)
    s = np.linspace(0, 1, 9)
    z = np.stack([0 * s, 0 * s, -s], 1)
    d = {}
    d["muslo"] = Malla().tubo(z * .46, .098 - .032 * s, jean, 18, (1, 1))
    d["canilla"] = Malla().tubo(z * .43, [.068, .07, .069, .064, .058, .055, .056, .063, .066], jean, 18, (1, 1))
    x = np.linspace(-.09, .21, 12)
    alto = np.interp(x, [-.09, -.04, .05, .1, .17, .21], [.085, .10, .095, .07, .052, .02])
    ancho = np.interp(x, [-.09, -.05, .1, .17, .21], [.03, .045, .052, .045, .015])
    a = np.linspace(0, 2 * np.pi, 21)
    P = np.stack([np.repeat(x[:, None], 21, 1), ancho[:, None] * np.cos(a),
                  np.maximum(alto[:, None] * (.5 + .5 * np.sin(a)), .0) - .01], 2)
    b = Malla().grilla(P, cuero)
    b.tubo([(-.03, 0, .06), (-.03, 0, .13), (-.03, 0, .2)], [.064, .06, .066], cuero, 16)
    suela = P.copy()
    suela[..., 1] *= 1.12
    suela[..., 2] = np.where(np.sin(a) > 0, .012, -.022)
    b.grilla(suela, (.02, .018, .016, 12))
    d["bota"] = b
    c = np.linspace(0, 1, 14)
    rx = np.interp(c, [0, .12, .4, .7, .82, .92, 1], [.15, .16, .15, .178, .165, .115, .055])
    d["torso"] = Malla().tubo(np.stack([.0 * c, 0 * c, c * .56], 1), rx, camp, 26, (1, 1), .68)
    d["torso"].tubo([(0, 0, .55), (.01, 0, .68)], [.052, .05], piel, 14)
    d["brazo"] = Malla().tubo(z * .3, .062 - .014 * s, camp, 16)
    d["brazo"].elipse((0, 0, -.004), (.063, .063, .058), camp, 12, 16)     # hombro
    d["antebrazo"] = Malla().tubo(z * .27, .049 - .011 * s, camp, 16)
    ma = Malla().elipse((0, 0, -.06), (.034, .022, .055), piel, 12, 14)
    for i in range(4):
        ma.tubo([((i - 1.5) * .015, 0, -.09), ((i - 1.5) * .017, .004, -.13), ((i - 1.5) * .015, .016, -.16)],
                [.009, .008, .005], piel, 8)
    d["mano"] = ma
    ca = Malla().elipse((0, 0, .1), (.092, .073, .115), piel, 24, 28)
    ca.elipse((.045, 0, .035), (.05, .048, .045), piel, 12, 16)
    ca.elipse((.094, 0, .08), (.02, .014, .022), piel, 10, 12)
    for q in (-1, 1):
        ca.elipse((.0, q * .073, .085), (.02, .01, .03), piel, 10, 12)
        ca.elipse((.081, q * .03, .11), (.012, .014, .009), (.02, .015, .012, 12), 8, 10)
    ca.elipse((-.014, 0, .135), (.098, .084, .102), (.045, .025, .014, 5), 20, 24)
    d["cabeza"] = ca
    return d


# ───────────────────────────── Texturas ─────────────────────────────

def foto(nombre):
    """Lee una textura escaneada; '_a' guarda la transparencia o la altura."""
    ruta = os.path.join(CARPETA, nombre)
    a = pygame.surfarray.array3d(pygame.image.load(ruta + ".jpg")).transpose(1, 0, 2)
    if os.path.exists(ruta + "_a.jpg"):
        h = pygame.surfarray.array3d(pygame.image.load(ruta + "_a.jpg")).transpose(1, 0, 2)[..., :1]
        a = np.concatenate([a, h], 2)
    return a[::-1] if nombre == "corteza" else a


def forma_hoja(cx, cy, l, w, a, lob=0.0):
    t = np.linspace(0, 1, 26)
    an = w * np.sin(np.pi * t ** .85) ** .8 * (1 + lob * np.sin(t * 25))
    x, y = np.r_[t * l, (t * l)[::-1]], np.r_[an, -an[::-1]]
    c, s = math.cos(a), math.sin(a)
    return np.stack([cx + x * c - y * s, cy + x * s + y * c], 1)


def con_alfa(sup, fondo):
    """RGBA listo para mipmaps: sin halo oscuro en los bordes."""
    a = np.concatenate([pygame.surfarray.array3d(sup),
                        pygame.surfarray.array_alpha(sup)[..., None]], 2).transpose(1, 0, 2).copy()
    a[a[..., 3] < 8, :3] = fondo
    return a


def tex_helecho(r):
    s = pygame.Surface((512, 1024), pygame.SRCALPHA)
    pygame.draw.line(s, (92, 112, 44), (256, 0), (256, 1010), 6)
    for i in range(34):
        t = i / 34
        y, l = 20 + 985 * t, 245 * math.sin(math.pi * min(1, .18 + t * .8)) ** .8 * (1.02 - t * .7)
        for q in (-1, 1):
            a = math.pi / 2 - q * 1.15
            c = [int(v * r.uniform(.85, 1.15)) for v in (78, 128, 40)]
            pygame.draw.polygon(s, c, forma_hoja(256, y, l, 9.5 - 4 * t, a, .4))
            pygame.draw.aaline(s, (60, 98, 32), (256, y), (256 + l * math.cos(a) * .9, y + l * math.sin(a) * .9))
    return con_alfa(s, (70, 116, 38))


def tex_musgo(g):
    n = 1024
    a = ruido(n, 30, g) * .4 + ruido(n, 128, g) * .35 + ruido(n, 256, g) * .25
    f = g.random((n, n))
    h = np.clip(a * .8 + f * .3 - .05, 0, 1)
    t = ruido(n, 8, g)[..., None]
    c = (np.array([72, 92, 30.]) * t + np.array([94, 104, 42.]) * (1 - t)) * (.35 + 1.1 * h[..., None])
    return np.concatenate([c, h[..., None] * 255], 2).clip(0, 255).astype("u1")


# ───────────────────────────── Matrices ─────────────────────────────

def mat(rot=None, t=(0, 0, 0)):
    m = np.eye(4)
    if rot is not None:
        m[:3, :3] = rot
    m[:3, 3] = t
    return m


def giro_y(a):                           # balanceo adelante / atrás en el plano x-z
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]])


def giro_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def perspectiva(fx, fy, n, f):
    return np.array([[fx, 0, 0, 0], [0, fy, 0, 0], [0, 0, -(f + n) / (f - n), -2 * f * n / (f - n)], [0, 0, -1, 0]])


def b(m):
    return np.asarray(m, "f4").T.tobytes()


# ───────────────────────────── Motor ─────────────────────────────

class JuegoReal(Juego):
    """Las mismas reglas que ardilla.py, sin sus dibujos planos."""

    def crear_dibujos(self):
        pass

    def crear_suelo(self):
        pass

    def crear_cielo(self):
        pass


class Motor:
    def __init__(self, ctx, j, tam, calidad=1, aviso=lambda t: None):
        self.ctx, self.j = ctx, j
        r, g = random.Random(5), np.random.default_rng(5)
        self.progs = {}
        aviso("Cargando la corteza...")
        self.obj = self.prog("obj", VS_OBJ, FS_OBJ)
        self.som = self.prog("som", VS_OBJ, FS_SOMBRA)
        self.pasto = self.prog("pasto", VS_PASTO, FS_PASTO)
        self.suelo = self.prog("suelo", VS_SUELO, FS_SUELO)
        self.pelo = self.prog("pelo", VS_PELO, FS_PELO)
        self.mota = self.prog("mota", VS_MOTA, FS_MOTA)
        for n, f in (("cielo", FS_CIELO), ("brillo", FS_BRILLO), ("rayos", FS_RAYOS),
                     ("final", FS_FINAL), ("capa", FS_CAPA)):
            self.prog(n, VS_PLENO, f)
        self.tex = {"tCorteza": self.textura(foto("corteza")), "tSeca": self.textura(foto("seca")), "tRoca": self.textura(foto("roca")), "tHierba": self.textura(foto("hierba"))}
        aviso("Juntando hojarasca...")
        self.tex.update(tHoja=self.textura(foto("hoja")), tHelecho=self.textura(tex_helecho(r)),
                        tSuelo=self.textura(foto("suelo")), tMusgo=self.textura(tex_musgo(g)),
                        tMapa=self.textura(self.mapa(g)))
        for n in ("tHoja", "tHelecho"):
            self.tex[n].repeat_x = self.tex[n].repeat_y = False
        aviso("Creciendo los árboles...")
        self.inst = ctx.buffer(reserve=32 * 4000, dynamic=True)
        self.pleno = ctx.buffer(np.array([-1, -1, 3, -1, -1, 3], "f4").tobytes())
        self.vao_pleno = {n: ctx.vertex_array(self.progs[n], [(self.pleno, "2f", "p")])
                          for n in ("cielo", "brillo", "rayos", "final", "capa")}
        self.mallas = {}
        self.hojas_arbol = 0
        for i in range(4):
            t, ra, c = arbol(i + 1)
            self.cargar(("tronco", i), t)
            self.cargar(("ramas", i), ra)
            self.cargar(("copa", i), c)
        self.cargar("bellota", malla_bellota())
        self.cargar("hongo", malla_hongo())
        self.cargar("roja", malla_flor("roja"))
        self.cargar("azul", malla_flor("azul"))
        self.cargar("blanca", malla_flor("blanca"))
        for i in range(2):
            self.cargar(("helecho", i), malla_helecho(i))
        for i in range(3):
            self.cargar(("piedra", i), malla_piedra(i))
        m = Malla()
        T, W = np.meshgrid(np.linspace(0, 1, 6), np.linspace(0, 1, 5), indexing="ij")
        m.grilla(np.stack([(T - .5), (W - .5) * .55, .12 * np.sin(T * 3.1) + .5 * (W - .5) ** 2], 2),
                 (.4, .2, .05, 11), np.stack([W, T], 2), False)
        self.cargar("hojita", m)
        m = Malla().elipse((0, 0, -.02), (.17, .17, .085), (.10, .062, .036, 10), 12, 20)
        m.tubo([(0, 0, .05), (.005, 0, .1), (0, 0, .16)], [.006, .005, .004], (.1, .25, .04, 0), 6)
        for q in (-1, 1):
            m.elipse((q * .03, 0, .165), (.033, .016, .005), (.12, .3, .05, 7), 6, 10)
        self.cargar("monticulo", m)
        for i, c in enumerate([(.8, .27, .02), (.05, .16, .75), (.8, .68, .12)]):
            m = Malla()
            for y0, y1, z in ((-.1, .75, .02), (-.75, .15, 0)):
                m.sumar([(0, y0, z), (1, y0 - .1, z), (1, y1, z), (0, y1, z)], [(0, 0, 1)] * 4,
                        [(0, 0), (1, 0), (1, 1), (0, 1)], (*c, 9), [0, 1, 2, 0, 2, 3])
            self.cargar(("ala", i), m)
        self.cargar("bicho", Malla().elipse((0, 0, 0), (.06, .5, .06), (.02, .015, .01, 0), 8, 8))
        for n, m in partes_humano().items():
            self.cargar(("humano", n), m)
        self.crear_cuerpo()
        aviso("Sembrando pasto...")
        # Suelo: disco con anillos que se abren con la distancia
        rr = np.r_[0, np.geomspace(.1, 220, 40)]
        a = np.linspace(0, 2 * np.pi, 49)
        q = np.stack([rr[:, None] * np.cos(a), rr[:, None] * np.sin(a)], 2).reshape(-1, 2)
        k = (np.arange(40)[:, None] * 49 + np.arange(48)[None]).ravel()
        idx = np.stack([k, k + 1, k + 49, k + 1, k + 50, k + 49], 1)
        self.vao_suelo = ctx.vertex_array(self.suelo, [(ctx.buffer(q.astype("f4").tobytes()), "2f", "p")],
                                          ctx.buffer(idx.astype("i4").tobytes()))
        self.vao_pasto = []
        for seg, lado, n in ((6, 6.25, 70000), (3, 25.0, 46000)):
            t = np.linspace(0, 1, seg + 1)
            tira = np.stack([np.tile([-1, 1], seg + 1), np.repeat(t, 2)], 1).astype("f4")
            d = g.random((n, 8)).astype("f4")
            d[:, :2] *= lado
            self.vao_pasto.append((ctx.vertex_array(self.pasto, [
                (ctx.buffer(tira.tobytes()), "2f", "v"),
                (ctx.buffer(d.tobytes()), "4f 4f/i", "g", "h")]), len(tira), lado))
        cuad = ctx.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], "f4").tobytes())
        self.vao_mota = ctx.vertex_array(self.mota, [(cuad, "2f", "v"),
                                                     (self.inst, "4f 4f/i", "i0", "i1")])
        self.polvo = g.random((420, 4))
        # Vegetación extra, sólo decorativa
        self.helechos, self.piedras, self.caidas = [], [], []
        for _ in range(230):
            x, y = r.uniform(0, L), r.uniform(0, L)
            if abs(corta(y - j.sendero(x))) > 1.9 and math.hypot(corta(x), corta(y)) > 1.2:
                self.helechos.append((x, y, r.uniform(.28, .62), r.uniform(0, 6), r.random(), r.randrange(2)))
        for _ in range(420):
            self.piedras.append((r.uniform(0, L), r.uniform(0, L), .025 + .2 * r.random() ** 4,
                                 r.uniform(0, 6), r.random(), r.randrange(3)))
        for _ in range(55000):
            self.caidas.append((r.uniform(0, L), r.uniform(0, L), r.uniform(.045, .095), r.uniform(0, 6), r.random()))
        self.arr = {
            "helechos": np.array(self.helechos), "piedras": np.array(self.piedras),
            "caidas": np.array(self.caidas),
            "arboles": np.array([(a["x"], a["y"], a["r"], (i * 2.4) % 6.28, (i * .618) % 1, a["v"])
                                 for i, a in enumerate(j.arboles)]),
            "plantas": np.array([(x, y, h, x * 7 % 6.28, y * 3.7 % 1, ["hongo", "roja", "azul", "blanca"].index(t))
                                 for x, y, t, h in j.plantas])}
        # Copias del mundo alrededor, para que el bosque se pierda a lo lejos
        self.tejas = np.array([(a * L, c * L) for a in (-1, 0, 1) for c in (-1, 0, 1)])
        self.capa_tex = None
        self.tam = self.blancos = None
        self.calidad = calidad
        self.cambiar(tam, calidad)

    def prog(self, n, v, f):
        self.progs[n] = self.ctx.program(vertex_shader=v, fragment_shader=f)
        return self.progs[n]

    def textura(self, a):
        t = self.ctx.texture((a.shape[1], a.shape[0]), a.shape[2], np.ascontiguousarray(a).tobytes())
        t.build_mipmaps()
        t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        t.anisotropy = 8.0
        return t

    def mapa(self, g):
        """R: sendero, G: cercanía de árboles, B: pasto."""
        n = 1024
        eje = np.arange(n) * L / n
        Y, X = np.meshgrid(eje, eje, indexing="ij")
        ru = ruido(n, 25, g) * .6 + ruido(n, 100, g) * .4
        s = np.clip((1.15 - np.abs(Y - (8 + 3 * np.sin(2 * np.pi * X / L))) + (ru - .5) * 1.3) * 1.4, 0, 1)
        t = np.zeros((n, n))
        for a in self.j.arboles:
            D = np.hypot(corta(X - a["x"]), corta(Y - a["y"]))
            t = np.maximum(t, np.clip((1.9 + ru - D) / 1.5, 0, 1))
        p = np.clip((ruido(n, 14, g) * .6 + ruido(n, 45, g) * .4 - .28) * 2.1, 0, 1)
        return (np.stack([s, t, p], 2) * 255).astype("u1")

    def vao(self, prog, vbo, ibo, inst=True):
        def fmt(campos):
            f, n = [], []
            for t, nom in campos:
                if nom in prog:
                    f.append(t + "f")
                    n.append(nom)
                else:
                    f.append(f"{int(t) * 4}x")
            return " ".join(f), n
        f, n = fmt([("3", "p"), ("3", "n"), ("2", "uv"), ("4", "col")])
        partes = [(vbo, f, *n)]
        if inst:
            f, n = fmt([("4", "i0"), ("4", "i1")])
            partes.append((self.inst, f + "/i", *n))
        return self.ctx.vertex_array(prog, partes, ibo)

    def cargar(self, clave, malla):
        v, i = malla.datos()
        vb, ib = self.ctx.buffer(v.tobytes()), self.ctx.buffer(i.tobytes())
        self.mallas[clave] = (self.vao(self.obj, vb, ib), self.vao(self.som, vb, ib), len(i))

    def crear_cuerpo(self):
        """Hocico, patas y bigotes. Ejes: x derecha, y adelante, z arriba."""
        def pelaje(clave, m):
            v, i = m.datos()
            self.mallas[clave] = self.vao(self.pelo, self.ctx.buffer(v.tobytes()),
                                          self.ctx.buffer(i.tobytes()), False)
        rojo, claro = (.15, .066, .026), (.30, .22, .14)
        m = Malla().elipse((0, .90, -.625), (.19, .36, .165), (*rojo, 1.), 40, 48, (1.2, .7))
        m.elipse((0, 1.19, -.575), (.095, .15, .075), (*rojo, .55), 30, 36, (.7, .45))
        pelaje("hocico", m)
        m = Malla()
        for q in (-1, 1):
            m.elipse((q * .15, .98, -.62), (.12, .2, .12), (*claro, .9), 30, 36, (.8, .5))
        pelaje("cachetes", m)
        s = np.linspace(0, 1, 12)
        pts = np.stack([.05 * (1 - s), -.62 + .62 * s, -.30 + .36 * s - .07 * s * s], 1)
        m = Malla().tubo(pts, np.interp(s, [0, .5, .85, 1], [.095, .068, .046, .046]), (*rojo, .75), 28, (.4, 1.))
        m.elipse((0, .03, -.005), (.052, .075, .034), (*rojo, .32), 22, 26, (.35, .25))
        dedos = Malla()
        for i in range(4):
            x = (i - 1.5) * .029
            y = .145 - .012 * abs(i - 1.5)
            m.tubo([(x * .8, .06, .004), (x * 1.1, .10, .012), (x * 1.3, y, -.006)], [.0165, .015, .011],
                   (*rojo, .16), 12, (.1, 1))
            dedos.tubo([(x * 1.3, y - .006, -.004), (x * 1.4, y + .022, -.004), (x * 1.45, y + .042, -.022)],
                       [.0085, .006, .001], (.035, .028, .022, 12), 10)
        pelaje("pata", m)
        self.cargar("garras", dedos)
        m = Malla().elipse((0, 1.325, -.515), (.042, .03, .03), (.035, .024, .022, 12), 20, 24)
        for q in (-1, 1):
            m.elipse((q * .017, 1.345, -.507), (.008, .006, .008), (.004, .003, .003, 0), 8, 10)
        self.cargar("nariz", m)
        r, m = random.Random(3), Malla()
        for q in (-1, 1):
            for i in range(9):
                t = np.linspace(0, 1, 12)
                l, al = r.uniform(.42, .72), r.uniform(-.10, .30)
                p = np.stack([q * (.07 + l * t), 1.2 + .22 * t * r.uniform(.2, 1), -.555 + (i % 3) * .013
                              + al * t - .24 * t * t], 1)
                m.tubo(p, .0021 * (1 - t) + .0004, (.10, .085, .07, 12), 5)
        self.cargar("bigotes", m)

    def cambiar(self, tam, calidad=None):
        """Crea los lienzos según el tamaño de la ventana y la calidad."""
        if calidad is not None:
            self.calidad = max(0, min(2, calidad))
        _, esc, self.n1, self.n2, sp, self.capas, ms = CALIDADES[self.calidad]
        w, h = max(64, int(tam[0] * esc)), max(36, int(tam[1] * esc))
        for o in self.blancos or []:
            o.release()
        c = self.ctx
        ms = min(ms, c.max_samples)
        self.tam, self.w, self.h, self.sp = tam, w, h, sp
        r1, r2 = c.renderbuffer((w, h), 4, samples=ms, dtype="f2"), c.renderbuffer((w, h), 1, samples=ms, dtype="f2")
        rz = c.depth_renderbuffer((w, h), samples=ms)
        self.fms = c.framebuffer([r1, r2], rz)
        self.tA, self.tB = c.texture((w, h), 4, dtype="f2"), c.texture((w, h), 1, dtype="f2")
        self.fA = c.framebuffer([self.tA, self.tB])
        q = (max(1, w // 4), max(1, h // 4))
        self.t1, self.t2, self.t3 = (c.texture(q, 4, dtype="f2") for _ in range(3))
        self.f1, self.f2, self.f3 = (c.framebuffer([t]) for t in (self.t1, self.t2, self.t3))
        for t in (self.tA, self.tB, self.t1, self.t2, self.t3):
            t.repeat_x = t.repeat_y = False
        self.tS = c.depth_texture((sp, sp))
        self.tS.compare_func = "<="
        self.tS.repeat_x = self.tS.repeat_y = False
        self.fS = c.framebuffer(depth_attachment=self.tS)
        self.blancos = [self.fms, self.fA, self.f1, self.f2, self.f3, self.fS, r1, r2, rz, self.tA, self.tB,
                        self.t1, self.t2, self.t3, self.tS]

    def poner(self, prog, **k):
        for n, v in k.items():
            if n in prog:
                if isinstance(v, bytes):
                    prog[n].write(v)
                else:
                    prog[n].value = v

    def lote(self, clave, datos, sombra=False, prefijo=1.0, M=None, tam=1.0):
        if not len(datos):
            return
        vo, vs, n = self.mallas[clave]
        p = self.som if sombra else self.obj
        self.poner(p, uM=b(M if M is not None else np.eye(4)), uTam=tam)
        self.inst.orphan()
        self.inst.write(np.asarray(datos[:4000], "f4").tobytes())
        cant = int(n * prefijo) // 6 * 6 if prefijo < 1 else n
        (vs if sombra else vo).render(moderngl.TRIANGLES, vertices=cant, instances=min(len(datos), 4000))

    def cerca(self, arr, dist, atras=1.0, tejas=False):
        """Filas de arr visibles, con posición relativa a la cámara."""
        d = arr[:, :2] - (self.cx, self.cy)
        d = (d + L / 2) % L - L / 2
        fil = arr
        if tejas:
            d = (d[None] + self.tejas[:, None]).reshape(-1, 2)
            fil = np.tile(arr, (9, 1))
        p = d @ (self.c, self.s)
        ok = (p > -atras) & (np.hypot(d[:, 0], d[:, 1]) < dist)
        return d[ok], fil[ok]

    def instancias(self, d, z, esc, giro, sem, rad=1.0):
        o = np.zeros((len(d), 8), "f4")
        o[:, :2] = d
        o[:, 2], o[:, 3], o[:, 4], o[:, 5], o[:, 6] = z, esc, giro, sem, rad
        return o

    def bosque(self, sombra):
        d, f = self.cerca(self.arr["arboles"], 34 if sombra else LEJOS, 34 if sombra else 5, True)
        z = -self.cz
        dist = np.hypot(d[:, 0], d[:, 1])
        for v in range(4):
            q = f[:, 5] == v
            I = self.instancias(d[q], z, 1.0, f[q, 3], f[q, 4])
            T = I.copy()
            T[:, 6] = f[q, 2]            # el tronco se ensancha según su radio
            D = dist[q]
            self.lote(("tronco", v), T, sombra)
            self.lote(("ramas", v), I[D < 34], sombra)
            if sombra:
                self.lote(("copa", v), I, True, .5, tam=1.35)
            else:
                self.ctx.enable_direct(0x809E)
                self.lote(("copa", v), I[D < 13])
                self.lote(("copa", v), I[(D >= 13) & (D < 28)], prefijo=.45, tam=1.5)
                self.lote(("copa", v), I[D >= 28], prefijo=.16, tam=2.5)
                self.ctx.disable_direct(0x809E)

    def objetos(self, sombra):
        j, z = self.j, -self.cz
        al = 12 if sombra else 24
        at = 12 if sombra else 1
        d, f = self.cerca(self.arr["plantas"], al, at)
        for i, n in enumerate(("hongo", "roja", "azul", "blanca")):
            q = f[:, 5] == i
            self.lote(n, self.instancias(d[q], z, f[q, 2], f[q, 3], f[q, 4]), sombra)
        d, f = self.cerca(self.arr["helechos"], al * 1.4, at)
        if not sombra:
            self.ctx.enable_direct(0x809E)
        for i in range(2):
            q = f[:, 5] == i
            self.lote(("helecho", i), self.instancias(d[q], z, f[q, 2], f[q, 3], f[q, 4]), sombra)
        if not sombra:
            self.ctx.disable_direct(0x809E)
        d, f = self.cerca(self.arr["piedras"], al * .8, at)
        for i in range(3):
            q = f[:, 5] == i
            self.lote(("piedra", i), self.instancias(d[q], z, f[q, 2], f[q, 3], f[q, 4]), sombra)
        be = np.array([(o["x"], o["y"], o["z"], i * 1.7 % 6.28, i * .37 % 1) for i, o in enumerate(j.bellotas)])
        d, f = self.cerca(be, 20, at)
        self.lote("bellota", self.instancias(d, z + f[:, 2], .85, f[:, 3], f[:, 4]), sombra)
        if j.monticulos:
            mo = np.array(j.monticulos, float)
            d, f = self.cerca(mo, 20, at)
            self.lote("monticulo", self.instancias(d, z, 1, f[:, 0], .3), sombra)
        for h in j.humanos:
            self.humano(h, sombra)
        if sombra:
            return
        d, f = self.cerca(self.arr["caidas"], (3.5, 5, 6.5)[self.calidad])
        self.lote("hojita", self.instancias(d, z + .012, f[:, 2], f[:, 3], f[:, 4]))
        ho = np.array(j.hojas)
        d, f = self.cerca(ho, 14)
        M = mat(giro_y(j.t * 1.7) @ np.array([[1, 0, 0], [0, math.cos(j.t), -math.sin(j.t)],
                                             [0, math.sin(j.t), math.cos(j.t)]]))
        self.lote("hojita", self.instancias(d, z + f[:, 2], .085, f[:, 3] + j.t, f[:, 3] * .37 % 1), M=M)
        for i, m in enumerate(j.mariposas):
            q = j.t * .5 + m["f"]
            x, y = m["x"] + 1.6 * math.sin(q), m["y"] + 1.6 * math.cos(q * 1.3)
            d, _ = self.cerca(np.array([[x, y]]), 12)
            if len(d):
                rumbo = math.atan2(-1.3 * math.sin(q * 1.3), math.cos(q)) - math.pi / 2
                I = self.instancias(d, z + .42 + .22 * math.sin(q * 3.1), .042, rumbo, .5)
                a = 1.15 * math.sin(j.t * 24 + i)
                for lado in (1, -1):
                    self.lote(("ala", m["c"]), I, M=mat(giro_y(a * lado) @ np.diag([lado, 1, 1])))
                self.lote("bicho", I)

    def humano(self, h, sombra):
        dx, dy = corta(h["x"] - self.cx), corta(h.get("y", 8) - self.cy)
        if math.hypot(dx, dy) > (14 if sombra else 25) or (not sombra and dx * self.c + dy * self.s < -1):
            return
        I = self.instancias(np.array([[dx, dy]]), -self.cz, 1.0, 0 if h["d"] > 0 else math.pi, .4)

        def pieza(n, M):
            self.lote(("humano", n), I, sombra, M=M)

        def pierna(f, y):
            muslo = .42 * math.sin(f)
            can = muslo - .75 * max(0, math.cos(f)) ** 1.5 - .06
            pie = np.array([.46 * math.sin(muslo) + .43 * math.sin(can), 0, -.46 * math.cos(muslo) - .43 * math.cos(can)])
            return muslo, can, pie, y
        p = [pierna(h["f"], .085), pierna(h["f"] + math.pi, -.085)]
        cad = -min(q[2][2] for q in p) + .08           # el pie más bajo apoya en el suelo
        for muslo, can, pie, y in p:
            o = np.array([0, y, cad])
            rod = o + [.46 * math.sin(muslo), 0, -.46 * math.cos(muslo)]
            pieza("muslo", mat(giro_y(muslo), o))
            pieza("canilla", mat(giro_y(can), rod))
            pieza("bota", mat(giro_y(can * .55), o + pie + [0, 0, -.06]))
        t = giro_z(.09 * math.sin(h["f"]))
        pieza("torso", mat(t @ giro_y(-.05), (0, 0, cad - .03)))
        pieza("cabeza", mat(giro_y(-.08), (.045, 0, cad + .6)))
        for q in (-1, 1):
            a = -.45 * q * math.sin(h["f"])
            hom = np.array([.01, q * .178, cad + .435])
            cod = hom + [.3 * math.sin(a), 0, -.3 * math.cos(a)]
            pieza("brazo", mat(giro_y(a), hom))
            pieza("antebrazo", mat(giro_y(a + .35), cod))
            pieza("mano", mat(giro_y(a + .4), cod + [.27 * math.sin(a + .35), 0, -.27 * math.cos(a + .35)]))

    def cuerpo(self, V):
        """La ardilla se ve a sí misma: se dibuja aparte, muy cerca."""
        j, c = self.j, self.ctx
        asp = self.w / self.h
        f = 1 / math.tan(math.radians(25))
        # x derecha, y adelante, z arriba  ->  cámara
        ejes = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1.]])
        VP = perspectiva(f / asp, f, .1, 5) @ ejes
        R = np.array([V[0, :3], -V[2, :3], V[1, :3]])
        sol = tuple(R @ SOL)
        som = self.sombra_cam
        for p in (self.obj, self.pelo):
            self.poner(p, uVP=b(VP), uSol=sol, uCuerpo=1.0, uSomCam=som, uViento=0.0)
        self.poner(self.pelo, uCapas=float(self.capas), uLargo=.05)
        uno = self.instancias(np.zeros((1, 2)), 0, 1, 0, .5)
        olf = .006 * math.sin(j.t * 17) * (math.sin(j.t * 1.7) > .2)
        M0 = mat(None, (0, 0, olf + .008 * math.sin(j.paso_fase * 2) * j.andar))
        come = j.comer_t > 0

        def capa(n, M):
            self.poner(self.pelo, uM=b(M))
            self.mallas[n].render(moderngl.TRIANGLES, instances=self.capas)
        for q in (-1, 1):
            ca, sa = math.cos(.45), math.sin(.45)     # mano algo levantada: se ven los dedos
            esp = np.array([[1, 0, 0], [0, ca, -sa], [0, sa, ca]]) @ np.diag([q, 1, 1.])
            if come:
                v = .012 * math.sin(j.t * 38)
                M = mat(giro_z(q * .35) @ esp, (q * .125, 1.13, -.40 + v))
            else:
                g = math.sin(j.paso_fase + (0 if q > 0 else 1.1)) * j.andar
                M = mat(giro_z(q * .06) @ esp, (q * .37, 1.17 + .2 * g, -.455 + .075 * max(0, g)))
                if j.estado == "aire":
                    M = mat(giro_z(-q * .25) @ esp, (q * .42, 1.42, -.40))
                elif j.estado == "tronco":
                    M[2, 3] += .05
            capa("pata", M)
            self.lote("garras", uno, M=M)
        if come:
            v = .012 * math.sin(j.t * 38)
            M = mat(np.eye(3) * 1.75, (0, 1.06, -.40 + v))
            self.lote("bellota", uno, M=M)
        capa("hocico", M0)
        g = 1 + .10 * j.cachetes             # se inflan con cada bellota
        capa("cachetes", M0 @ mat(np.diag([g, 1, 1]), (0, 0, .012 * j.cachetes)))
        self.lote("nariz", uno, M=M0)
        self.lote("bigotes", uno, M=M0 @ mat(None, (0, 0, olf * 2)))

    def dibujar(self, destino, vista, capa=None):
        """Dibuja un cuadro completo en 'destino', dentro del rectángulo 'vista'."""
        j, ctx = self.j, self.ctx
        self.cx, self.cy = j.x, j.y
        trote = abs(math.sin(j.paso_fase)) * .02 * j.andar if j.estado == "suelo" else 0
        self.cz = cz = j.z + OJO + .02 + trote + .004 * math.sin(j.t * 2)
        self.c, self.s = c, s = math.cos(j.yaw), math.sin(j.yaw)
        pit = j.pitch + j.temblor * .03 * math.sin(j.t * 55)
        cp, sp = math.cos(pit), math.sin(pit)
        V = np.eye(4)
        V[0, :3], V[1, :3], V[2, :3] = (-s, c, 0), (-c * sp, -s * sp, cp), (-c * cp, -s * cp, -sp)
        fx = j.focal / base.CX
        VP = perspectiva(fx, fx * self.w / self.h, .025, 260) @ V

        # Sombras: proyección desde el sol, ajustada a la grilla para que no tiemble
        e1 = np.cross(SOL, [0, 0, 1])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(e1, SOL)
        R = 13.0
        px = 2 * R / self.sp
        o = np.array([c * 7, s * 7, -cz])
        cam = np.array([self.cx, self.cy, cz])
        ox, oy = (o + cam) @ e1, (o + cam) @ e2
        ox, oy = round(ox / px) * px - cam @ e1, round(oy / px) * px - cam @ e2
        LZ = np.eye(4)
        LZ[0, :3], LZ[0, 3] = e1 / R, -ox / R
        LZ[1, :3], LZ[1, 3] = e2 / R, -oy / R
        LZ[2, :3], LZ[2, 3] = -SOL / 32, (o @ SOL) / 32
        self.LZ = LZ
        comun = dict(uSol=tuple(SOL), uCam=(self.cx, self.cy), uCz=cz, uT=j.t, uLuz=b(LZ),
                     uSombraPx=float(self.sp), uViento=1.0, uCuerpo=0.0, uTam=1.0)
        unidad = {}
        for i, (n, t) in zip((0, 1, 2, 3, 4, 5, 6, 14, 15), self.tex.items()):
            t.use(i)
            unidad[n] = i
        unidad["tSombra"] = 7
        for p in self.progs.values():
            self.poner(p, **comun)
            self.poner(p, **{k: v for k, v in unidad.items()})
        ctx.disable(moderngl.BLEND | moderngl.CULL_FACE)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.depth_func = "<="
        self.poner(self.som, uVP=b(LZ))
        self.fS.use()
        self.fS.clear(depth=1.0)
        self.bosque(True)
        self.objetos(True)
        self.luz_en_camara(cam)

        self.tS.use(7)
        self.fms.use()
        self.fms.clear(0, 0, 0, 0, depth=1.0)
        for p in (self.obj, self.suelo, self.pasto, self.mota):
            self.poner(p, uVP=b(VP))
        self.bosque(False)
        self.objetos(False)
        for (vao, n, lado), cant, ancho, rango in zip(
                self.vao_pasto, (self.n1, self.n2), (.0026, .0075), ((.10, 3.1), (2.0, 12.4))):
            if cz > 4 and lado < 10:
                continue
            self.poner(self.pasto, uLado=lado, uAncho=ancho, uRango=rango)
            vao.render(moderngl.TRIANGLE_STRIP, vertices=n, instances=cant)
        self.vao_suelo.render()
        self.progs["cielo"]["uInv"].write(b(np.linalg.inv(VP)))
        self.vao_pleno["cielo"].render()
        self.motas(V)
        if j.vista_ardilla:
            # Borra sólo la profundidad: el cuerpo siempre queda adelante
            self.fms.color_mask = ((False,) * 4,) * 2
            self.fms.clear(depth=1.0)
            self.fms.color_mask = ((True,) * 4,) * 2
            self.cuerpo(V)
        ctx.copy_framebuffer(self.fA, self.fms)

        # Posproceso
        ctx.disable(moderngl.DEPTH_TEST)
        self.tA.use(8)
        self.tB.use(9)
        br = self.progs["brillo"]
        for k, (fb, tex) in enumerate(((self.f1, 8), (self.f2, 10), (self.f1, 11), (self.f2, 10))):
            self.t1.use(10)
            self.t2.use(11)
            fb.use()
            paso = 1.0 if k < 2 else 3.0
            w, h = self.t1.size
            self.poner(br, tA=tex, uPrimero=float(k == 0), uPaso=(paso / w, 0.) if k % 2 == 0 else (0., paso / h))
            self.vao_pleno["brillo"].render()
        q = VP @ np.r_[SOL * 100, 1]
        frente = q[3] > 0
        sx, sy = (q[0] / q[3] * .5 + .5, q[1] / q[3] * .5 + .5) if frente else (0, 0)
        cos = -V[2, :3] @ SOL
        self.poner(self.progs["rayos"], tA=8, tB=9,
                   uSolP=(float(sx), float(sy), float(np.clip((cos - .05) * 2.2, 0, 1)) if frente else 0.))
        self.f3.use()
        self.vao_pleno["rayos"].render()
        self.t2.use(11)
        self.t3.use(12)
        destino.use()
        destino.clear(0, 0, 0)
        destino.viewport = vista
        dic = (base.FOCAL_HUMANA - j.focal) / (base.FOCAL_HUMANA - base.FOCAL_ARDILLA)
        self.poner(self.progs["final"], tA=8, tB=9, tBrillo=11, tRayos=12, uPx=(1 / self.w, 1 / self.h),
                   uT=j.t % 10, uDicro=float(np.clip(dic, 0, 1)), uFoco=1.6 if j.z < 1 else 5.0)
        self.vao_pleno["final"].render()
        if capa is not None:
            if self.capa_tex is None or self.capa_tex.size != capa.get_size():
                if self.capa_tex:
                    self.capa_tex.release()
                self.capa_tex = ctx.texture(capa.get_size(), 4)
            self.capa_tex.write(pygame.image.tobytes(capa, "RGBA"))
            self.capa_tex.use(13)
            self.progs["capa"]["tA"].value = 13
            ctx.enable(moderngl.BLEND)
            ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
            self.vao_pleno["capa"].render()
            ctx.disable(moderngl.BLEND)

    def luz_en_camara(self, cam):
        """¿Le da el sol a la ardilla? Prueba el rayo contra copas y troncos cercanos."""
        x, y = cam[0], cam[1]
        meta = .30 + .70 * float(math.sin(x * 2.1 + 1.3 * math.sin(y * 1.7)) + math.sin(y * 2.6 + x) > .2)
        previa = getattr(self, "sombra_cam", meta)
        self.sombra_cam = previa + (meta - previa) * .08

    def motas(self, V):
        """Polvo flotando en los rayos y el aroma de las bellotas."""
        j, ctx = self.j, self.ctx
        lado = 7.0
        p = self.polvo
        o = np.zeros((len(p), 8), "f4")
        mov = np.array([.10 * j.t, .06 * j.t])
        o[:, :2] = (p[:, :2] * lado + mov - (self.cx, self.cy) + lado / 2) % lado - lado / 2
        o[:, 2] = p[:, 2] * 3.2 + .1 * np.sin(j.t + p[:, 3] * 9) - (self.cz if self.cz < 2 else 1.6)
        o[:, 3] = .0025 + .005 * p[:, 3]
        o[:, 4:7] = (1.6, 1.25, .8)
        filas = [o]
        if j.vista_ardilla:
            be = np.array([(q["x"], q["y"], q["z"]) for q in j.bellotas])
            d, f = self.cerca(be, 10, 0)
            for i in range(9):
                t = (j.t * .3 + i / 9) % 1
                a = np.zeros((len(d), 8), "f4")
                a[:, 0] = d[:, 0] + .05 * t * np.sin(t * 8 + i + j.t)
                a[:, 1] = d[:, 1] + .05 * t * np.cos(t * 7 + i)
                a[:, 2] = f[:, 2] + .13 + .5 * t - self.cz
                a[:, 3] = .008 + .022 * t
                a[:, 4:7] = np.array([1.5, .95, .25]) * (1 - t) * min(1, t * 6) * .8
                a[:, 7] = 1
                filas.append(a)
        o = np.vstack(filas)[:4000]
        self.poner(self.mota, uEjes=np.array([V[0, :3], V[1, :3], -V[2, :3]], "f4").tobytes())
        ctx.enable(moderngl.BLEND)
        ctx.blend_func = moderngl.ONE, moderngl.ONE
        self.fms.depth_mask = False
        self.inst.orphan()
        self.inst.write(o.astype("f4").tobytes())
        self.vao_mota.render(moderngl.TRIANGLE_STRIP, vertices=4, instances=len(o))
        self.fms.depth_mask = True
        ctx.disable(moderngl.BLEND)


# ───────────────────────────── Ventana ─────────────────────────────

def abrir():
    for a, v in ((pygame.GL_CONTEXT_MAJOR_VERSION, 3), (pygame.GL_CONTEXT_MINOR_VERSION, 3),
                 (pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE),
                 (pygame.GL_CONTEXT_FORWARD_COMPATIBLE_FLAG, 1)):
        pygame.display.gl_set_attribute(a, v)
    f = pygame.OPENGL | pygame.DOUBLEBUF | pygame.RESIZABLE
    try:
        return pygame.display.set_mode((1280, 720), f, vsync=1)
    except pygame.error:                 # sin sincronización vertical
        return pygame.display.set_mode((1280, 720), f)


def main():
    if not os.path.exists(os.path.join(CARPETA, "corteza.jpg")):
        print("Falta la carpeta 'texturas': tiene que estar junto a ardilla_real.py")
        return 1
    pygame.init()
    pygame.display.set_caption("Ojos de ardilla: preparando el bosque...")
    try:
        abrir()
        ctx = moderngl.create_context(require=330)
    except Exception as e:
        print("No pude iniciar OpenGL 3.3 en esta compu:", e)
        print("Podés usar la versión liviana:  python ardilla.py")
        pygame.quit()
        return 1
    fuentes = base.crear_fuentes()

    def aviso(t):
        pygame.event.pump()
        pygame.display.set_caption("Ojos de ardilla: " + t)
    j = JuegoReal()
    motor = Motor(ctx, j, pygame.display.get_window_size(), 1, aviso)
    pygame.display.set_caption("Ojos de ardilla")
    base.AYUDA[-1:-1] = ["C   calidad gráfica"]
    sonidos = base.crear_sonidos()
    reloj = pygame.time.Clock()
    intro, ayuda = True, True
    lentos, medidos, manual = 0.0, 0, False
    while True:
        ms = reloj.tick(60)
        dt = min(.05, ms / 1000)
        # Si no llega a 25 cuadros por segundo, baja un escalón de calidad
        if not manual and motor.calidad > 0:
            lentos, medidos = lentos + ms, medidos + 1
            if medidos >= 45:
                if lentos / medidos > 40:
                    motor.cambiar(motor.tam, motor.calidad - 1)
                lentos, medidos = 0.0, 0
        una_vez = set()
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                pygame.quit()
                return 0
            if e.type != pygame.KEYDOWN:
                continue
            if e.key == pygame.K_f:
                pygame.display.toggle_fullscreen()
            elif intro:
                intro = False
                j.pitch = .02
            elif e.key == pygame.K_v:
                j.vista_ardilla = not j.vista_ardilla
            elif e.key == pygame.K_h:
                ayuda = not ayuda
            elif e.key == pygame.K_c:
                manual = True
                motor.cambiar(motor.tam, (motor.calidad + 1) % 3)
                j.decir("Calidad " + CALIDADES[motor.calidad][0])
            elif e.key == pygame.K_SPACE:
                una_vez.add("saltar")
            elif e.key == pygame.K_e:
                una_vez.add("enterrar")
        if intro:
            acciones = j.piloto()
        else:
            t = pygame.key.get_pressed()
            acciones = {a for tecla, a in base.TECLAS.items() if t[tecla]} | una_vez
        j.paso(dt, acciones)
        for n in j.sonidos:
            if n in sonidos:
                sonidos[n].play()
        j.sonidos.clear()
        W, H = pygame.display.get_window_size()
        esc = min(W / 16, H / 9)
        w, h = max(16, int(esc * 16)), max(9, int(esc * 9))
        if (w, h) != motor.tam:
            motor.cambiar((w, h))
        capa = pygame.Surface((1280, 720), pygame.SRCALPHA)
        base.interfaz(capa, j, fuentes, ayuda, intro)
        motor.dibujar(ctx.screen, ((W - w) // 2, (H - h) // 2, w, h), capa)
        pygame.display.flip()


if __name__ == "__main__":
    sys.exit(main())
