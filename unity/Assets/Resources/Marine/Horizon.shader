Shader "Marine/Horizon" {
SubShader {
Tags {"Queue"="Background" "RenderType"="Background" "PreviewType"="Skybox"}
Cull Off ZWrite Off
Pass {
CGPROGRAM
#pragma vertex vert
#pragma fragment frag
#include "UnityCG.cginc"
#include "Atmosphere.cginc"
struct Sky { float4 pos:SV_POSITION; float3 dir:TEXCOORD0; };
Sky vert(float4 v:POSITION){ Sky o; o.pos=UnityObjectToClipPos(v); o.dir=v.xyz; return o; }
float4 frag(Sky i):SV_Target {return float4(skyColor(normalize(i.dir)),1);}
ENDCG
}
}
}
