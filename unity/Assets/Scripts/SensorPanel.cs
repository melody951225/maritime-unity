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
    float scaleUI => Mathf.Min(Screen.width/1200f,Screen.height/800f,Mathf.Max(1,Screen.height/940f));
    float Height => Screen.height/scaleUI;
    float Width => Screen.width/scaleUI;
    float Left=>Mathf.Clamp(Width*.148f,198,260);
    float Right=>Mathf.Clamp(Width*.30f,410,640);
    float Bottom=>Height-142;
    string feed="RGB";
    string workspace="SENSORS";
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
    // GUI.DrawTexture does not clip to the plot rectangle. Keep telemetry strokes
    // inside their owning panel so stale history cannot draw across the 3D view.
    static bool ClipSegment(Rect r,ref Vector2 a,ref Vector2 b){
        float dx=b.x-a.x,dy=b.y-a.y;
        float t0=0f,t1=1f;
        bool Clip(float p,float q){
            if(Mathf.Abs(p)<0.00001f)return q>=0f;
            float t=q/p;
            if(p<0f){if(t>t1)return false;if(t>t0)t0=t;}
            else {if(t<t0)return false;if(t<t1)t1=t;}
            return true;
        }
        if(!Clip(-dx,a.x-r.xMin)||!Clip(dx,r.xMax-a.x)||
           !Clip(-dy,a.y-r.yMin)||!Clip(dy,r.yMax-a.y))return false;
        var start=a; a=start+new Vector2(dx,dy)*t0; b=start+new Vector2(dx,dy)*t1;
        return true;
    }
    static void PlotLine(Rect clip,Vector2 a,Vector2 b,Color color,float thickness){
        // RotateAroundPivot operates in the current GUI group. Drawing in a
        // clipped local group prevents the transformed texture from escaping
        // into the 3D viewport when the plot is partially off screen.
        GUI.BeginGroup(clip);
        Line(a-clip.position,b-clip.position,color,thickness);
        GUI.EndGroup();
    }
    static void Label(Rect r,string text,Color c){
        var old=GUI.contentColor;
        GUI.contentColor=c;
        GUI.Label(r,text);
        GUI.contentColor=old;
    }
    void LateUpdate(){
        if(cam && Screen.width>0 && Screen.height>0){
            cam.rect=new Rect(Left/Width,142/Height,1-(Left+Right)/Width,Bottom/Height);
            if(cam.orthographic)cam.orthographicSize=Mathf.Max(105,105/cam.aspect);
        }
        if(state==null||selected==null||feed!="RGB"||muted.Contains(selected))return;
        if(rendered==state&&renderedId==selected)return;
        if(!lens){
            lens=new GameObject("Sensor RGB").AddComponent<Camera>();
            lens.enabled=false;
            lens.targetTexture=rgb=new RenderTexture(1280,720,24);
            lens.aspect=16f/9;
            lens.clearFlags=CameraClearFlags.Skybox;
        }
        var t=Locate(selected);
        Capture.Align(lens,t,ActiveCamera());
        lens.Render();
        rendered=state;
        renderedId=selected;
    }
    void ReleaseMonitor(){
        if(waterfall)Destroy(waterfall);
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
        bool fan=s.sensor=="sonar" && s.fov<=Mathf.PI;
        float angle=s.fov>0?s.fov/2:Mathf.PI;
        float radius=Mathf.Min(r.width*.46f,r.height*(fan?.81f:.43f));
        var center=new Vector2(r.x+r.width*.5f,r.y+r.height*(fan?.91f:.5f));
        Vector2 Point(float a,float d)=>center+new Vector2(Mathf.Sin(a),-Mathf.Cos(a))*d;
        var hits=s.detections??Array.Empty<Hit>();
        float range=s.range_max>0?s.range_max:100;
        if(s.range_max<=0)foreach(var hit in hits)while(range<Mathf.Max(hit.true_range,hit.range))range*=2;
        Fill(r,new Color(.015f,.105f,.15f));
        if(Event.current.type==EventType.Repaint){
            for(int j=1;j<=4;j++){
                float d=radius*j/4;
                for(int i=0;i<72;i++)Line(Point((i/36f-1)*angle,d),Point(((i+1)/36f-1)*angle,d),grid);
            }
            for(int k=-4;k<=4;k++)Line(center,Point(k/4f*angle,radius),grid);
            if(s.sensor=="radar" && s.rotation_period_s>0){
                float beam=s.scan_azimuth_deg*Mathf.Deg2Rad;
                for(int j=30;j>=0;j--)Line(center,Point(beam-j*.012f,radius),new Color(.18f,1,.52f,.2f-j*.006f),2);
                Line(center,Point(beam,radius),aqua,2);
                float peak=-999;
                int count=0;
                foreach(var ping in Recent(s)){
                    float age=(s.tick-ping.tick)/(50*s.rotation_period_s);
                    if(age>=1)break;
                    foreach(var hit in ping.detections??Array.Empty<Hit>()){
                        if(hit.range>range)continue;
                        var at=Point(hit.azimuth,radius*hit.range/range);
                        float size=Mathf.Clamp(hit.snr_db/7,3,8);
                        Fill(new Rect(at.x-size/2,at.y-size/2,size,size),new Color(.44f,1,.42f,1-.8f*age));
                        peak=Mathf.Max(peak,hit.snr_db);
                        count++;
                    }
                }
                GUI.Label(r,$"  {range:F0} m   {s.scan_azimuth_deg:F0}°   {count} echoes"+(count>0?$"   peak {peak:F1} dB":""));
                return;
            }
            foreach(var h in hits){
                if(h.range>range||h.true_range>range)continue;
                var p=Point(h.true_azimuth,radius*h.true_range/range);
                Fill(new Rect(p.x-5,p.y-5,10,10),gold);
                p=Point(h.azimuth,radius*h.range/range);
                Fill(new Rect(p.x-3,p.y-3,6,6),aqua);
            }
        }
        GUI.Label(r,$"  {hits.Length} returns  /  {range} m"+(s.sound_speed_m_s>0?$"  /  {s.sound_speed_m_s:F0} m/s  {s.absorption_db_km:F1} dB/km":""));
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
            var truthA=XY(a.tick,a.value.truth); var truthB=XY(b.tick,b.value.truth);
            if(ClipSegment(r,ref truthA,ref truthB))PlotLine(r,truthA,truthB,gold,2);
            var measuredA=XY(a.tick,a.value.measured); var measuredB=XY(b.tick,b.value.measured);
            if(ClipSegment(r,ref measuredA,ref measuredB))PlotLine(r,measuredA,measuredB,aqua,2);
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
    bool Key(Rect r,string name,bool active){
        var old=GUI.backgroundColor;
        GUI.backgroundColor=active?aqua:Color.white;
        bool hit=GUI.Button(r,name);
        GUI.backgroundColor=old;
        if(active)Fill(new Rect(r.x+3,r.yMax-3,r.width-6,2),aqua);
        return hit;
    }
    static readonly string[] feeds={"radar","RGB","sonar","sidescan","lidar"}, instruments={"gps","imu","dvl"};
    [Serializable] class AlgorithmCommand { public string op="algorithm", action, name; }
    void Algorithm(string action,string name=null){
        if(Reviewing)return;
        Send(JsonUtility.ToJson(new AlgorithmCommand{action=action,name=name}));
    }
    void Workstation(Rect r){
        var a=state.algorithm;
        string title=a==null?"No algorithm status":$"{a.name}   /   {(a.running?"RUNNING":"STOPPED")}";
        Label(new Rect(r.x,r.y,r.width,30),"ALGORITHM WORKSTATION",aqua);
        GUI.Label(new Rect(r.x,r.y+34,r.width,34),title);
        if(a!=null&&!string.IsNullOrEmpty(a.error))GUI.Label(new Rect(r.x,r.y+70,r.width,48),a.error);
        if(GUI.Button(new Rect(r.x,r.y+88,120,28),"Load Hold"))Algorithm("load","hold_heading");
        if(GUI.Button(new Rect(r.x+130,r.y+88,90,28),"Start"))Algorithm("start");
        if(GUI.Button(new Rect(r.x+230,r.y+88,90,28),"Stop"))Algorithm("stop");
        GUI.Label(new Rect(r.x,r.y+135,r.width,70),"插件接口：algorithms/*.py\nAlgorithm.reset(sim) / step(sim)");
    }
    void Bank(Rect r,string[] channels,ref string choice,bool upper,string[] devices){
        bool Has(string name)=>name=="RGB"||devices.Contains(name);
        if(!Has(choice))choice=channels.FirstOrDefault(Has);
        float w=r.width/channels.Length;
        for(int i=0;i<channels.Length;i++){
            string name=channels[i];
            GUI.enabled=Has(name);
            if(Key(new Rect(r.x+i*w,r.y,w-2,30),name=="sidescan"?"SSS":name.ToUpperInvariant(),choice==name)){
                choice=name;channel=null;scroll=Vector2.zero;
            }
        }
        GUI.enabled=true;
        if(choice==null)return;
        bool off=choice=="RGB"?muted.Contains(selected):current.disabled?.Contains(choice)==true;
        GUI.enabled=!Reviewing && (choice=="RGB"||current.devices!=null);
        if(GUI.Button(new Rect(r.x,r.y+35,152,25),off?"OFF  /  Enable":"ON  /  Disable"))Toggle(choice,off);
        GUI.enabled=true;
        if(GUI.Button(new Rect(r.xMax-95,r.y+35,95,25),"Enlarge"))Expand(upper?"Feed":"Data");
        if(choice=="RGB" && current.cameras?.Length>1 &&
           GUI.Button(new Rect(r.x+155,r.y+35,r.width-255,25),ActiveCamera().name+" >")){
            cameraIndex=(cameraIndex+1)%current.cameras.Length;
            rendered=null;
        }
        var content=new Rect(r.x,r.y+65,r.width,r.height-65);
        if(upper)ShowFeed(content);else Details(current,content);
    }
    void ShowFeed(Rect r){
        if(feed=="RGB"){CameraPanel(r);return;}
        var sample=current.samples?.FirstOrDefault(v=>v.sensor==feed);
        if(sample!=null && feed=="sidescan")Waterfall(r,sample);
        else if(sample!=null)Scope(r,sample);
        else GUI.Label(r,current.disabled?.Contains(feed)==true?"Sampling disabled":"Waiting for sample");
    }
    void Panel(){
        float x=Width-Right;
        Fill(new Rect(x,0,Right,Bottom),ink);
        Label(new Rect(x+12,7,Right-24,24),"SENSORS    /    "+selected,aqua);
        string[] workspaces={"SENSORS","ALGORITHM","LOG"};
        float ww=(Right-24)/3f;
        for(int i=0;i<3;i++)if(Key(new Rect(x+12+i*ww,34,ww-2,25),workspaces[i],workspace==workspaces[i]))workspace=workspaces[i];
        if(workspace=="ALGORITHM") { Workstation(new Rect(x+12,70,Right-24,Bottom-82)); return; }
        if(workspace=="LOG"){
            GUI.Label(new Rect(x+12,70,Right-24,40),$"{status}\nmode {state.mode}  time scale {state.time_scale:F1}x");
            GUI.Label(new Rect(x+12,120,Right-24,100),"控制报文与状态日志\nTCP JSON / 10 Hz state stream\nPX4: "+(state.mavlink_enabled?"connected":"not connected"));
            return;
        }
        var devices=current.devices??current.samples?.Select(v=>v.sensor).ToArray()??Array.Empty<string>();
        float split=70+(Bottom-70)*.45f;
        Bank(new Rect(x+12,70,Right-24,split-76),feeds,ref feed,true,devices);
        Bank(new Rect(x+12,split+4,Right-24,Bottom-split-12),instruments,ref tab,false,devices);
    }
    void Expand(string kind){
        expanded=kind;
        floating=new Rect(Width*.12f,32,Width*.72f,Bottom-50);
    }
    void WindowContent(int id){
        var r=new Rect(10,34,floating.width-20,floating.height-44);
        if(expanded=="Feed")ShowFeed(r);else Details(current,r);
        if(GUI.Button(new Rect(floating.width-74,4,68,24),"Close"))expanded=null;
        GUI.DragWindow(new Rect(0,0,floating.width-80,32));
    }
    void OnGUI(){
        var original=GUI.matrix;
        GUI.matrix=Matrix4x4.Scale(new Vector3(scaleUI,scaleUI,1));
        if(Screen.width<=0||Screen.height<=0)return;
        Controls();
        Timeline();
        current=state?.entities?.FirstOrDefault(v=>v.id==selected);
        if(current!=null){
            Helm(current);
            Panel();
            if(expanded!=null){
                floating.width=Mathf.Min(Width-20,floating.width);
                floating.height=Mathf.Min(Bottom-10,floating.height);
                floating=GUI.Window(6371,floating,WindowContent,selected+"   /   "+(expanded=="Feed"?feed:tab));
                floating.x=Mathf.Clamp(floating.x,0,Width-floating.width);
                floating.y=Mathf.Clamp(floating.y,0,Bottom-floating.height);
            }
        }
        GUI.matrix=original;
    }
}
