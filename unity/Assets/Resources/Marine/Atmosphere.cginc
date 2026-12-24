float noise21(float2 p){
    float2 u=frac(p);
    u=u*u*(3-2*u);
    float2 i=floor(p);
    float4 a=frac(sin(dot(i,float2(17.27,39.41))+float4(0,17.27,39.41,56.68))*4375.23);
    return lerp(lerp(a.x,a.y,u.x),lerp(a.z,a.w,u.x),u.y);
}
float cloud(float2 p){
    float f=0;
    float amp=.52;
    for(int k=0;k<5;k++){
        f+=amp*noise21(p);
        p=mul(float2x2(1.7,1.2,-1.2,1.7),p);
        amp*=.51;
    }
    return f;
}
float3 skyColor(float3 ray){
    float h=saturate(ray.y);
    float3 sun=normalize(float3(-.48,.47,.75));
    float3 sky=lerp(float3(.83,.9,.93),float3(.13,.42,.74),pow(h,.53));
    float2 uv=ray.xz/(h+.03)*1.55;
    float f=cloud(uv);
    sky=lerp(sky,lerp(float3(.72,.78,.85),float3(1,.99,.96),smoothstep(.48,.78,f)),smoothstep(.47,.69,f)*smoothstep(.02,.2,h));
    float d=saturate(dot(ray,sun));
    return sky+float3(1,.87,.62)*(.24*pow(d,12)+.53*pow(d,300)+2*pow(d,4800));
}
