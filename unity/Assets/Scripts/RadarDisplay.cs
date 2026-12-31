using System;
using UnityEngine;

public sealed partial class SeaView {
    Texture2D dial,sweep,blip;
    float displayRange=300;
    GUIStyle radarText;
    static readonly Color phosphor=new Color(.65f,.96f,.32f);

    // Cache polar geometry once. Only the transparent sector rotates.
    static Texture2D ScopeTexture(int size,Func<float,float,Color> pixel){
        var tex=new Texture2D(size,size,TextureFormat.RGBA32,true){wrapMode=TextureWrapMode.Clamp,filterMode=FilterMode.Trilinear};
        var data=new Color32[size*size];
        for(int y=0;y<size;y++)for(int x=0;x<size;x++){
            float u=(2*x+1f)/size-1,v=(2*y+1f)/size-1;
            float radius=Mathf.Sqrt(u*u+v*v);
            if(radius<=1)data[y*size+x]=pixel(radius,Mathf.Repeat(Mathf.Atan2(u,v)*Mathf.Rad2Deg,360));
        }
        tex.SetPixels32(data);
        tex.Apply(true,true);
        return tex;
    }
    static float NearestMark(float a,float step)=>Mathf.Abs(a-step*Mathf.Round(a/step));
    void BuildDial(){
        dial=ScopeTexture(768,(r,a)=>{
            float tick=NearestMark(a,10)<.15f?.065f:NearestMark(a,5)<.15f?.04f:.021f;
            if(r>.993f || (r>1-tick && NearestMark(a,1)<.135f))return phosphor;
            bool circle=NearestMark(r,.1f)<.004f && NearestMark(a,2)<.52f;
            bool spoke=NearestMark(a,15)*r<.18f && NearestMark(r,.023f)<.006f;
            return circle||spoke?new Color(.38f,.76f,.18f,.85f):Color.clear;
        });
        sweep=new Texture2D(BeamSize,BeamSize,TextureFormat.RGBA32,false){wrapMode=TextureWrapMode.Clamp};
        for(int y=0;y<BeamSize;y++)for(int x=0;x<BeamSize;x++){
            float u=x+.5f-BeamSize/2,v=y+.5f-BeamSize/2;
            int i=y*BeamSize+x;
            radii[i]=Mathf.Sqrt(u*u+v*v);
            bearings[i]=Mathf.Atan2(u,v)*Mathf.Rad2Deg;
        }
        blip=ScopeTexture(48,(r,a)=>new Color(.72f,1,.32f,r<.49f?1:.55f*(1-r)));
        radarText=new GUIStyle(GUI.skin.label){alignment=TextAnchor.MiddleCenter,padding=new RectOffset(),wordWrap=false};
        radarText.normal.textColor=phosphor;
    }

    const int BeamSize=512;
    readonly float[] bearings=new float[BeamSize*BeamSize],radii=new float[BeamSize*BeamSize];
    readonly Color32[] beamPixels=new Color32[BeamSize*BeamSize];
    float lastAngle=float.NaN;
    void UpdateSweep(float angle){
        if(lastAngle==angle)return;
        lastAngle=angle;
        for(int i=0;i<beamPixels.Length;i++){
            float d=radii[i];
            if(d>BeamSize/2)continue;
            float lag=Mathf.Repeat(angle-bearings[i],360);
            float fade=Mathf.Max(0,1-lag/108);
            beamPixels[i]=Mathf.Min(lag,360-lag)*Mathf.Deg2Rad*d<1.5f
                ?new Color32(174,255,90,255)
                :new Color32(46,242,56,(byte)(150*fade*fade*(.45f+1.1f*d/BeamSize)));
        }
        sweep.SetPixels32(beamPixels);
        sweep.Apply(false);
    }

    void RadarDisplay(Rect r,Sample s){
        if(Event.current.type!=EventType.Repaint)return;
        if(!dial)BuildDial();
        GUI.BeginGroup(r);
        var bounds=new Rect(0,0,r.width,r.height);
        Fill(bounds,Color.black);
        var c=bounds.center;
        float radius=Mathf.Min(r.width,r.height)*.5f-19;
        if(radius<30){GUI.EndGroup();return;}
        var face=new Rect(c.x-radius,c.y-radius,2*radius,2*radius);
        Vector2 At(float deg,float d)=>c+new Vector2(Mathf.Sin(deg*Mathf.Deg2Rad),-Mathf.Cos(deg*Mathf.Deg2Rad))*d;
        void Caption(Vector2 p,string text)=>GUI.Label(new Rect(p.x-24,p.y-9,48,18),text,radarText);
        float heading=current.rpy_deg[2];
        float angle=s.scan_azimuth_deg;
        foreach(var m in current.mounts??Array.Empty<MountData>())
            if(m.name=="radar" && m.rpy_deg?.Length==3)angle+=m.rpy_deg[2];
        UpdateSweep(angle);
        GUI.DrawTexture(face,sweep);
        GUI.DrawTexture(face,dial);
        radarText.fontSize=radius>180?13:10;
        for(int a=0;a<360;a+=radius>190?10:30)Caption(At(a,radius+11),a.ToString());
        float range=Mathf.Min(displayRange,s.range_max);
        for(int i=2;i<10;i+=2)Caption(At(0,radius*i/10)+Vector2.right*13,(range*i/10).ToString("0.#"));
        int count=0;
        foreach(var ping in Recent(s)){
            float age=(s.tick-ping.tick)/(50*s.rotation_period_s);
            if(age>=1)break;
            foreach(var hit in ping.detections??Array.Empty<Hit>()){
                float distance=hit.range,bearing=hit.azimuth*Mathf.Rad2Deg;
                // Reproject earlier measurements at the current ship pose, including antenna offset.
                if(hit.estimated_position?.Length==3){
                    float n=hit.estimated_position[0]-current.ned[0],e=hit.estimated_position[1]-current.ned[1];
                    distance=Mathf.Sqrt(n*n+e*e);
                    bearing=Mathf.Atan2(e,n)*Mathf.Rad2Deg-heading;
                }
                if(distance>range)continue;
                var p=At(bearing,radius*distance/range);
                float size=Mathf.Clamp(hit.snr_db*.22f+8,9,22);
                var old=GUI.color;
                GUI.color=new Color(1,1,1,1-.72f*age);
                GUI.DrawTexture(new Rect(p.x-size/2,p.y-size/2,size,size),blip);
                GUI.color=old;
                count++;
            }
        }
        for(int j=0;j<5;j++){
            Fill(new Rect(c.x-j-1,c.y-5+2*j,2,2),Color.white);
            Fill(new Rect(c.x+j-1,c.y-5+2*j,2,2),Color.white);
        }
        Caption(new Vector2(26,12),"H-UP");
        Caption(new Vector2(r.width-27,12),Mathf.Repeat(angle,360).ToString("000")+"°");
        Caption(new Vector2(28,r.height-12),$"{range:0.#} m");
        Caption(new Vector2(r.width-28,r.height-12),$"{count} hits");
        GUI.EndGroup();
    }
}
