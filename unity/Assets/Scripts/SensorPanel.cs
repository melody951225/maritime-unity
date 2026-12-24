using System;
using System.Linq;
using System.Collections.Generic;
using UnityEngine;

public sealed partial class SeaView {
    [Serializable] class Switch {
        public string op="sensor",id,sensor;
        public int generation;
        public bool enabled;
    }
    static readonly Color ink=new Color(.022f,.065f,.104f,.97f), aqua=new Color(.2f,.93f,.82f),
        gold=new Color(1,.72f,.24f), grid=new Color(.14f,.28f,.35f);
    float scaleUI => Mathf.Min(Screen.width/1130f,Screen.height/745f,1.35f);
    float Height => Screen.height/scaleUI;
    float Width => Screen.width/scaleUI;
    Rect floating;
    string tab,channel,expanded;
    Camera lens;
    RenderTexture rgb;
    Packet rendered;
    string renderedId;
    readonly HashSet<string> muted=new HashSet<string>();
    Vector2 scroll;
    static void Fill(Rect r,Color c){
        var old=GUI.color;
        GUI.color=c;
        GUI.DrawTexture(r,Texture2D.whiteTexture);
        GUI.color=old;
    }
    static void Line(Vector2 a,Vector2 b,Color c,float thickness=1){
        var matrix=GUI.matrix;
        var d=b-a;
        GUIUtility.RotateAroundPivot(Mathf.Atan2(d.y,d.x)*Mathf.Rad2Deg,a);
        Fill(new Rect(a.x,a.y,d.magnitude,thickness),c);
        GUI.matrix=matrix;
    }
    static void Label(Rect r,string text,Color c){
        var old=GUI.contentColor;
        GUI.contentColor=c;
        GUI.Label(r,text);
        GUI.contentColor=old;
    }
    void LateUpdate(){
        if(state==null||selected==null||muted.Contains(selected))return;
        if(rendered==state&&renderedId==selected)return;
        if(!lens){
            lens=new GameObject("Sensor RGB").AddComponent<Camera>();
            lens.enabled=false;
            lens.targetTexture=rgb=new RenderTexture(640,360,24);
            lens.aspect=16f/9;
            lens.clearFlags=CameraClearFlags.Skybox;
        }
        var t=Locate(selected);
        lens.transform.position=t.position+Vector3.up*4+t.forward*3;
        lens.transform.rotation=Quaternion.LookRotation(t.forward-Vector3.up*.14f);
        lens.Render();
        rendered=state;
        renderedId=selected;
    }
    void ReleaseMonitor(){
        if(lens)Destroy(lens.gameObject);
        if(rgb){rgb.Release();Destroy(rgb);}
    }
    public void Toggle(string sensor,bool enabled){
        if(Reviewing)return;
        if(sensor=="RGB"){
            if(enabled)muted.Remove(selected);else muted.Add(selected);
            rendered=null;
        }else Send(JsonUtility.ToJson(new Switch{id=selected,generation=state.generation,sensor=sensor,enabled=enabled}));
    }
    void CameraPanel(Rect r){
        Fill(r,Color.black);
        if(!muted.Contains(selected)&&rgb&&renderedId==selected)GUI.DrawTexture(r,rgb,ScaleMode.ScaleToFit);
        else GUI.Label(r,"   RGB  /  "+(muted.Contains(selected)?"OFF":"Waiting"));
    }
    void Scope(Rect r,Sample s){
        bool fan=s.sensor=="sonar";
        float angle=fan?s.fov/2:Mathf.PI;
        float radius=r.height*(fan?.81f:.43f);
        var center=new Vector2(r.x+r.width*.5f,r.y+r.height*(fan?.91f:.5f));
        Vector2 Point(float a,float d)=>center+new Vector2(Mathf.Sin(a),-Mathf.Cos(a))*d;
        var hits=s.detections??Array.Empty<Hit>();
        float range=100;
        foreach(var hit in hits)while(range<Mathf.Max(hit.true_range,hit.range))range*=2;
        Fill(r,new Color(.015f,.105f,.15f));
        if(Event.current.type==EventType.Repaint){
            for(int j=1;j<=4;j++){
                float d=radius*j/4;
                for(int i=0;i<72;i++)Line(Point((i/36f-1)*angle,d),Point(((i+1)/36f-1)*angle,d),grid);
            }
            for(int k=-4;k<=4;k++)Line(center,Point(k/4f*angle,radius),grid);
            foreach(var h in hits){
                var p=Point(h.true_azimuth,radius*h.true_range/range);
                Fill(new Rect(p.x-5,p.y-5,10,10),gold);
                p=Point(h.azimuth,radius*h.range/range);
                Fill(new Rect(p.x-3,p.y-3,6,6),aqua);
            }
        }
        GUI.Label(r,$"  {hits.Length} returns    /    {range} m");
    }
    void Plot(Rect r,string sensor,Pair metric){
        Fill(r,new Color(.025f,.1f,.15f));
        if(Event.current.type!=EventType.Repaint)return;
        var frames=review??live;
        int last=Reviewing?cursor:frames.Count-1;
        var series=new List<(int tick,Pair value)>();
        double min=metric.measured,max=min;
        for(int i=last;i>=0 && i>last-120;i--){
            var p=frames[i].packet;
            if(p.generation!=state.generation||p.tick<state.tick-500)break;
            var body=Array.Find(p.entities,v=>v.id==selected);
            var sample=body?.samples?.FirstOrDefault(v=>v.sensor==sensor);
            var pair=sample?.pairs?.FirstOrDefault(v=>v.label==metric.label);
            if(pair==null)break;
            if(series.Count>0&&series[series.Count-1].tick==sample.tick)continue;
            series.Add((sample.tick,pair));
            min=Math.Min(min,Math.Min(pair.measured,pair.truth));
            max=Math.Max(max,Math.Max(pair.measured,pair.truth));
        }
        for(int i=1;i<=4;i++)Fill(new Rect(r.x,r.y+r.height*i/5,r.width,1),grid);
        Vector2 XY(int t,double v)=>new Vector2(r.xMax-(state.tick-t)*r.width/510,r.yMax-6-(r.height-12)*(float)((v-min)/Math.Max(1e-10,max-min)));
        for(int i=1;i<series.Count;i++){
            var a=series[i-1];var b=series[i];
            Line(XY(a.tick,a.value.truth),XY(b.tick,b.value.truth),gold,2);
            Line(XY(a.tick,a.value.measured),XY(b.tick,b.value.measured),aqua,2);
        }
        GUI.Label(r,"  "+metric.label+"  /  "+metric.unit+"     10 s");
    }
    void Details(Body body,Rect r){
        var sample=body.samples?.FirstOrDefault(s=>s.sensor==tab);
        if(sample==null){
            GUI.Label(r,body.disabled?.Contains(tab)==true?"Sampling disabled":"Waiting for sample");
            return;
        }
        bool scan=tab=="radar"||tab=="sonar";
        var rows=sample.pairs??Array.Empty<Pair>();
        int digits=6;
        GUI.Label(new Rect(r.x,r.y,r.width,24),$"{tab.ToUpperInvariant()}   {sample.tick/50f:F2} s    "+
            (tab=="gps"?sample.num_satellites+" satellites":tab=="dvl"?(sample.bottom_lock?"Bottom lock":"No lock"):""));
        float y=r.y+25;
        if(scan){
            float h=r.height*.39f;
            Scope(new Rect(r.x,y,r.width,h),sample);
            y+=h+4;
        }
        if(rows.Length==0){GUI.Label(new Rect(r.x,y,r.width,28),scan?"No returns":"No paired data");return;}
        Pair active=rows.FirstOrDefault(v=>v.label==channel)??rows[0];
        float w=r.width/4;
        Rect Cell(int n)=>new Rect(r.x+n*w,y,w,22);
        GUI.Label(Cell(0),"Channel");
        Label(Cell(1),"Measured",aqua);
        Label(Cell(2),"Truth",gold);
        GUI.Label(Cell(3),"Error");
        y+=23;
        float listHeight=Mathf.Min(rows.Length*24+2,(r.yMax-y)*.6f);
        scroll=GUI.BeginScrollView(new Rect(r.x,y,r.width,listHeight),scroll,new Rect(0,0,r.width-20,rows.Length*24));
        for(int i=0;i<rows.Length;i++){
            var p=rows[i];
            if(GUI.Button(new Rect(0,24*i,w-4,23),p.label))channel=p.label;
            string fmt=(p.label=="latitude"||p.label=="longitude")?"F"+digits:"F3";
            Label(new Rect(w,i*24,w,23),p.measured.ToString(fmt),aqua);
            Label(new Rect(2*w,i*24,w,23),p.truth.ToString(fmt),gold);
            GUI.Label(new Rect(3*w,i*24,w,23),(p.measured-p.truth).ToString(fmt));
        }
        GUI.EndScrollView();
        y+=listHeight+4;
        Plot(new Rect(r.x,y,r.width,r.yMax-y),tab,active);
    }
    Body current;
    void Panel(){
        float x=Width-419;
        Fill(new Rect(x-12,12,420,Height-88),ink);
        Label(new Rect(x,20,250,26),"SENSORS   /   "+selected,aqua);
        GUI.enabled=!Reviewing;
        if(GUI.Button(new Rect(x+235,19,72,22),muted.Contains(selected)?"RGB OFF":"RGB ON"))Toggle("RGB",muted.Contains(selected));
        GUI.enabled=true;
        if(GUI.Button(new Rect(x+310,19,86,22),"Enlarge"))Expand("RGB");
        CameraPanel(new Rect(x,47,396,204));
        var devices=current.devices??current.samples?.Select(v=>v.sensor).ToArray()??Array.Empty<string>();
        if(devices.Length==0)return;
        if(!devices.Contains(tab))tab=devices[0];
        float w=396f/devices.Length;
        for(int i=0;i<devices.Length;i++){
            var name=devices[i];
            GUI.backgroundColor=name==tab?aqua:Color.white;
            if(GUI.Button(new Rect(x+i*w,258,w-1,26),name.ToUpperInvariant())){
                tab=name;scroll=Vector2.zero;channel=null;
            }
        }
        GUI.backgroundColor=Color.white;
        bool off=current.disabled?.Contains(tab)==true;
        GUI.enabled=!Reviewing && current.devices!=null;
        if(GUI.Button(new Rect(x,291,175,24),tab.ToUpperInvariant()+(off?" OFF   /   Enable":" ON   /   Disable")))Toggle(tab,off);
        GUI.enabled=true;
        if(GUI.Button(new Rect(x+310,291,86,24),"Enlarge"))Expand("Data");
        Details(current,new Rect(x,321,396,Height-406));
    }
    void Expand(string kind){
        expanded=kind;
        floating=new Rect(Width*.12f,32,Width*.72f,Height-124);
    }
    void WindowContent(int id){
        var r=new Rect(10,34,floating.width-20,floating.height-44);
        if(expanded=="RGB")CameraPanel(r);else Details(current,r);
        if(GUI.Button(new Rect(floating.width-74,4,68,24),"Close"))expanded=null;
        GUI.DragWindow(new Rect(0,0,floating.width-80,32));
    }
    void OnGUI(){
        var original=GUI.matrix;
        GUI.matrix=Matrix4x4.Scale(new Vector3(scaleUI,scaleUI,1));
        Fill(new Rect(12,12,210,Height-80),ink);
        Controls();
        Timeline();
        current=state?.entities?.FirstOrDefault(v=>v.id==selected);
        if(current!=null){
            Panel();
            if(expanded!=null){
                floating=GUI.Window(6371,floating,WindowContent,selected+"   /   "+(expanded=="RGB"?"RGB":tab));
                floating.x=Mathf.Clamp(floating.x,0,Width-floating.width);
                floating.y=Mathf.Clamp(floating.y,0,Height-floating.height-65);
            }
        }
        GUI.matrix=original;
    }
}
