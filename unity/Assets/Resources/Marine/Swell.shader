Shader "Marine/Swell" {
SubShader {
Tags {"Queue"="Transparent" "RenderType"="Transparent"}
Blend SrcAlpha OneMinusSrcAlpha
Cull Off ZWrite Off
Pass {
CGPROGRAM
#pragma vertex vert
#pragma fragment frag
#pragma target 3.0
#include "UnityCG.cginc"
#include "Atmosphere.cginc"
float _Clock, _Chop;
struct Wave {float4 pos:SV_POSITION; float3 world:TEXCOORD0;};
float swell(float2 p){
    return _Chop*(.085*sin(dot(p,float2(.46,.73))+_Clock*1.63)+.047*sin(dot(p,float2(1.36,-.49))-_Clock*2.3)+.024*sin(dot(p,float2(1.74,2.1))+_Clock*3.4));
}
Wave vert(float4 v:POSITION){
    Wave o;
    o.world=mul(unity_ObjectToWorld,v).xyz;
    o.world.y+=swell(o.world.xz);
    o.pos=mul(UNITY_MATRIX_VP,float4(o.world,1));
    return o;
}
float ripple(float2 p){
    return noise21(p*float2(2.3,6.5)+_Clock*.98)+.45*noise21(p*float2(8,13)-_Clock*1.7)+.2*noise21(p*float2(12,26)+_Clock*2.5);
}
float4 frag(Wave i):SV_Target{
    float3 eye=_WorldSpaceCameraPos-i.world;
    float dist=length(eye);
    float2 p=i.world.xz;
    float2 e=float2(.04,0);
    float h=swell(p), r=ripple(p);
    float2 slope=(h-float2(swell(p+e),swell(p+e.yx)))*25;
    slope+=(r-float2(ripple(p+e),ripple(p+e.yx)))*.51*_Chop/(1+dist*.041);
    slope*=1-.85*smoothstep(25,150,dist);
    float3 n=normalize(float3(slope.x,1,slope.y));
    float3 v=normalize(eye);
    float3 reflection=reflect(-v,n);
    float f=pow(1-saturate(dot(n,v)),4);
    float3 water=lerp(float3(.018,.20,.28),float3(.03,.46,.48),saturate(.37+h*2+noise21(.037*p)*.32));
    float3 col=lerp(water,skyColor(reflection),.055+.87*f);
    col+=float3(1,.92,.71)*pow(saturate(dot(reflection,normalize(float3(-.48,.47,.75)))),540)*1.6;
    col=lerp(col,float3(.78,.86,.91),smoothstep(130,680,dist));
    return float4(col,lerp(.65,.985,saturate(1.45-abs(v.y)*1.5)));
}
ENDCG
}
}
}
