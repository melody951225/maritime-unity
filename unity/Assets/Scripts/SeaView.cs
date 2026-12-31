using System;
using System.Collections.Generic;
using System.IO;
using System.Net.Sockets;
using System.Text;
using System.Threading.Tasks;
using UnityEngine;

public sealed partial class SeaView : MonoBehaviour
{
    [Serializable] public class Pair { public string label,unit; public double measured,truth; }
    [Serializable] public class Hit { public float[] estimated_position; public string target; public float range,azimuth,true_range,true_azimuth,snr_db,delay_s; }
    [Serializable] public class CollisionData {
        public string type;
        public float radius,length,width,height;
        public float[] offset;
    }
    [Serializable] public class GeometryData { public float length,width,height,draft; }
    [Serializable] public class PerceptionData {
        public string material;
        public float rcs,reflectivity;
        public bool radar_visible,sonar_visible,lidar_visible;
    }
    [Serializable] public class MountData {
        public string name;
        public float range,fov;
        public int beams;
        public float[] offset,rpy_deg;
    }
    [Serializable] public class Sample {
        public string sensor;
        public int tick,num_satellites;
        public bool bottom_lock;
        public float fov,scan_azimuth_deg,rotation_period_s,range_max,sound_speed_m_s,absorption_db_km;
        public int[] image_row;
        public Pair[] pairs;
        public Hit[] detections;
    }
    [Serializable] public class Body {
        public string id, kind, mission,model,platform;
        public float[] ned, rpy_deg;
        public float radius, level_cmd, speed_cmd, heading_cmd;
        public float[] path_ne;
        public bool embedded;
        public CollisionData collision;
        public GeometryData geometry;
        public PerceptionData perception;
        public MountData[] mounts,cameras;
        public Sample[] samples;
        public string[] devices,disabled;
    }
    [Serializable] public class EnvironmentState {
        public float wind_speed, wind_direction, wave_height, current_speed, current_direction, visibility, temperature_c=10,salinity_ppt=35,ph=8;
    }
    [Serializable] public class AlgorithmState { public string name, error; public bool running; }
    [Serializable] public class Track { public int system; public float[] ned; public float age; }
    readonly Dictionary<int, GameObject> external = new Dictionary<int,GameObject>();
    public const int ProxyLayer = 30;
    [Serializable] public class Packet {
        public string[] worlds;
        public string type, world, terrain, prefab, error;
        public bool ok, paused;
        public int generation, tick;
        public float time, depth;
        public string mode;
        public string control_mode;
        public float time_scale;
        public bool mavlink_enabled;
        public EnvironmentState environment;
        public AlgorithmState algorithm;
        public double elapsed;
        public Body[] entities;
        public Track[] telemetry;
    }
    [Serializable] class Drive {
        public string op = "drive", id;
        public float speed, heading;
    }
    readonly Dictionary<string, GameObject> models = new Dictionary<string, GameObject>();
    readonly Dictionary<string, Transform> proxies = new Dictionary<string, Transform>();
    readonly Dictionary<string, LineRenderer> routes = new Dictionary<string, LineRenderer>();
    Material routeMaterial;
    TcpClient client;
    Packet state;
    bool stopped;
    string status = "Connecting", selected;
    float speed, heading;
    GameObject floor;
    Coast coast;
    Seascape sea;
    Camera cam;
    int mode=1;
    public Camera View(int choice){
        mode=choice;
        cam.orthographic=mode==0;
        cam.fieldOfView=44;
        if(mode==0){
            cam.transform.position=new Vector3(0,185,-125);
            cam.transform.LookAt(Vector3.zero);
        } else if(state!=null){
            string focus=selected;
            if(mode==2) foreach(var b in state.entities) if(b.kind=="target"){focus=b.id;break;}
            if(focus==null)return cam;
            var obj=Locate(focus);
            float scale=focus=="buoy"?.56f:1;
            if(mode==2){
                cam.transform.position=obj.position+new Vector3(-9,4,-12)*scale;
                cam.transform.LookAt(obj.position+Vector3.up*1.25f);
            }else {
                cam.transform.position=obj.position-obj.forward*6.5f+obj.right*3.1f+Vector3.up*2.8f;
                cam.transform.LookAt(obj.position+obj.forward*1.4f+Vector3.up*.35f);
            }
        }
        return cam;
    }

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Boot() {
        if (!FindObjectOfType<SeaView>()) new GameObject("SeaView").AddComponent<SeaView>();
    }

    async void Start() {
        Application.runInBackground = true;
        coast = gameObject.AddComponent<Coast>();
        sea=gameObject.AddComponent<Seascape>();
        sea.Init();
        cam = Camera.main;
        if (!cam) cam = new GameObject("Camera").AddComponent<Camera>();
        cam.orthographic = true;
        cam.orthographicSize = 105;
        cam.transform.position = new Vector3(0,185,-125);
        cam.transform.LookAt(Vector3.zero);
        cam.clearFlags = CameraClearFlags.Skybox;
        cam.backgroundColor = new Color(.05f,.19f,.26f);
        if (!FindObjectOfType<Light>()) {
            Light sun = new GameObject("Sun").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.transform.rotation = Quaternion.Euler(50,30,0);
        }
        foreach(var light in FindObjectsOfType<Light>()) if(light.type==LightType.Directional){
            light.transform.rotation=Quaternion.LookRotation(new Vector3(.48f,-.47f,-.75f));
            light.color=new Color(1,.94f,.84f);
            light.intensity=1.15f;
            light.shadows=LightShadows.Soft;
        }
        floor = Shape("Seabed", PrimitiveType.Cube, new Color(.08f,.32f,.41f));
        floor.layer=ProxyLayer;
        floor.transform.localScale = new Vector3(1000,1,1000);
        while (!stopped) {
            try {
                using (client = new TcpClient()) {
                    await client.ConnectAsync("127.0.0.1", int.Parse(Environment.GetEnvironmentVariable("SEA_PORT") ?? "8765"));
                    using (var input = new StreamReader(client.GetStream())) {
                        while (!stopped) {
                            string line = await input.ReadLineAsync();
                            if (stopped || line == null) break;
                            Packet msg = JsonUtility.FromJson<Packet>(line);
                            if (msg.type == "state") Receive(msg,line);
                            else status = msg.ok ? "Command accepted" : msg.error;
                        }
                    }
                }
            } catch (Exception e) { if (!stopped) Debug.LogWarning(e.Message); }
            if (stopped) return;
            status = "Disconnected - retrying";
            latestLive=null;
            if (!Reviewing) state = null;
            foreach(var marker in external.Values) marker.SetActive(false);
            await Task.Delay(1500);
        }
    }

    GameObject Shape(string id, PrimitiveType shape, Color color) {
        var go = GameObject.CreatePrimitive(shape);
        go.name = id;
        go.transform.SetParent(transform);
        go.GetComponent<Renderer>().material.color = color;
        return go;
    }

    public void Draw(Packet msg) {
        if (state == null || state.generation != msg.generation || state.world!=msg.world || resetScene) {
            foreach (var go in models.Values) {go.SetActive(false); Destroy(go);}
            foreach (var line in routes.Values) Destroy(line.gameObject);
            resetScene=false;
            models.Clear(); proxies.Clear();
            routes.Clear();
            selected = null;
            worldIndex=Array.IndexOf(msg.worlds??Array.Empty<string>(),msg.world);
            status = "Connected";
            coast.Load(msg.prefab ?? msg.world,msg.terrain ?? msg.world);
            floor.transform.position = Vector3.down * (msg.depth + .5f);
        }
        state = msg;
        RenderSettings.fogDensity=2f/Mathf.Max(10,msg.environment?.visibility??565);
        sea.UpdateSea(msg.time,(msg.terrain ?? msg.world)=="harbor");
        foreach(var marker in external.Values) marker.SetActive(false);
        if(msg.telemetry != null) foreach(var track in msg.telemetry) {
            if(!external.TryGetValue(track.system,out GameObject marker)) {
                marker=Shape("MAV "+track.system,PrimitiveType.Sphere,Color.magenta);
                marker.transform.localScale=Vector3.one*3;
                external.Add(track.system,marker);
            }
            marker.SetActive(true);
            marker.transform.position=new Vector3(track.ned[1],-track.ned[2],track.ned[0]);
        }
        foreach (Body b in msg.entities) {
            if (!models.TryGetValue(b.id, out GameObject go)) {
                go = BuildBody(b);
                models.Add(b.id, go);
                if (selected == null && Vehicle(b)) Select(b);
            }
            var a = b.rpy_deg;
            go.transform.SetPositionAndRotation(new Vector3(b.ned[1], -b.ned[2], b.ned[0]),
                Quaternion.Euler(0,a[2],0) * Quaternion.Euler(-a[1],0,0) * Quaternion.Euler(0,0,-a[0]));
            if(proxies.TryGetValue(b.id,out var proxy))proxy.rotation=Quaternion.Euler(0,a[2],0);
            DrawRoute(b);
        }
        View(mode);
    }

    void DrawRoute(Body b){
        if(!routes.TryGetValue(b.id,out LineRenderer line)){
            var go=new GameObject("Route / "+b.id);
            go.transform.SetParent(transform,false);
            line=go.AddComponent<LineRenderer>();
            go.layer=2;
            line.useWorldSpace=true;
            line.widthMultiplier=.22f;
            line.material=routeMaterial ?? (routeMaterial=new Material(Shader.Find("Unlit/Color")));
            line.material.color=new Color(1,.52f,.08f,.92f);
            line.startColor=line.endColor=new Color(1,.52f,.08f,.92f);
            line.numCapVertices=3;
            routes.Add(b.id,line);
        }
        // A planned route belongs to a running mission. Clear it during manual
        // control and after stop so the old orange guide cannot remain in scene.
        int n=b.mission=="running"?(b.path_ne?.Length??0)/2:0;
        if(n==0){line.positionCount=0;return;}
        line.positionCount=n+1;
        line.SetPosition(0,new Vector3(b.ned[1],-b.ned[2]+.45f,b.ned[0]));
        for(int i=0;i<n;i++)line.SetPosition(i+1,new Vector3(b.path_ne[i*2+1],-b.ned[2]+.45f,b.path_ne[i*2]));
    }

    bool Vehicle(Body b) => b.kind == "USV" || b.kind == "UAV" || b.kind == "UUV";
    void Select(Body b) {
        cameraIndex=0; selected=b.id; speed=b.speed_cmd; heading=b.heading_cmd; level=b.level_cmd;
        tab=channel=expanded=null;
        scroll=Vector2.zero;
        feed=b.kind=="USV" && Array.IndexOf(b.devices??Array.Empty<string>(),"radar")>=0?"radar":"RGB";
        displayRange=300;
        rendered=null;
    }
    public void Send(string json) {
        if (Reviewing) return;
        try {
            byte[] data = Encoding.UTF8.GetBytes(json + "\n");
            client.GetStream().Write(data, 0, data.Length);
        } catch (Exception e) { status = e.Message; }
    }
    public void SaveFrame(){
        string folder=System.IO.Path.Combine(Application.dataPath,"../../.work/images");
        string name=$"{state.world}-{state.generation}-{state.tick}-{selected}-{ActiveCamera()?.name}";
        Capture.Save(Locate(selected),ActiveCamera(),System.IO.Path.Combine(folder,name));
        File.WriteAllText(System.IO.Path.Combine(folder,name+".json"),JsonUtility.ToJson(state));
        status="Saved "+name;
    }
    float level;
    [Serializable] class VerticalDrive : Drive { public float down; }
    [Serializable] class SimpleCommand { public string op, value; public float down; }
    [Serializable] class ScaleCommand { public string op="time_scale"; public float value; }
    [Serializable] class EnvironmentCommand { public string op="environment"; public EnvironmentState values; }
    void SetMode(string value){ Send(JsonUtility.ToJson(new SimpleCommand{op="mode",value=value})); }
    void SetControlMode(string value){ Send(JsonUtility.ToJson(new SimpleCommand{op="control_mode",value=value})); }
    void SetScale(float value){ Send(JsonUtility.ToJson(new ScaleCommand{value=value})); }
    void SetEnvironment(EnvironmentState value){ Send(JsonUtility.ToJson(new EnvironmentCommand{values=value})); }
    void DriveStep(Body b,float deltaSpeed,float turn,float up,bool stop=false){
        if(Reviewing || b.id!=selected)return;
        speed=stop?0:Mathf.Clamp(speed+deltaSpeed,0,12);
        heading=Mathf.Repeat(heading+turn,360);
        if(b.kind=="USV"){
            Send(JsonUtility.ToJson(new Drive{id=b.id,speed=speed,heading=heading}));
            return;
        }
        level=stop?b.ned[2]:level-up;
        level=b.kind=="UAV"?Mathf.Clamp(level,-10000,-.1f):Mathf.Clamp(level,.1f,state.depth);
        Send(JsonUtility.ToJson(new VerticalDrive{id=b.id,speed=speed,heading=heading,down=level}));
    }
    int worldIndex;
    Vector2 sideScroll, leftScroll;
    void Controls(){
        Fill(new Rect(0,0,Left,Bottom),ink);
        GUI.BeginGroup(new Rect(10,10,Left-20,Bottom-20));
        float w=Left-38;
        leftScroll=GUI.BeginScrollView(new Rect(0,0,w+18,Bottom-20),leftScroll,new Rect(0,0,w,780+(state?.entities.Length??0)*40));
        Label(new Rect(0,0,w,24),"MARINE   /   "+Screen.width+" x "+Screen.height,aqua);
        GUI.Label(new Rect(0,26,w,46),status);
        if(state!=null){
            GUI.Label(new Rect(0,74,w,24),$"{state.world}    {state.time:F1} s");
            GUI.Label(new Rect(0,96,w,22),$"Unity  {(status.StartsWith("Connected")?"●":"○")}   Python  ●   PX4  {(state.mavlink_enabled?"●":"○")}");
            var list=state.worlds;
            if(list!=null && list.Length>0){
                worldIndex=Mathf.Clamp(worldIndex,0,list.Length-1);
                if(GUI.Button(new Rect(0,124,28,29),"<"))worldIndex=(worldIndex+list.Length-1)%list.Length;
                if(GUI.Button(new Rect(w-30,124,28,29),">"))worldIndex=(worldIndex+1)%list.Length;
                GUI.Label(new Rect(32,126,w-64,26),list[worldIndex]);
                if(GUI.Button(new Rect(0,158,w/2,28),"Load")&&!Reviewing)
                    Send("{\"op\":\"load\",\"world\":\""+list[worldIndex]+"\"}");
#if UNITY_EDITOR
                if(GUI.Button(new Rect(w/2,158,w/2,28),"Studio"))
                    UnityEditor.EditorApplication.ExecuteMenuItem("Maritime/Scenario Studio");
#endif
            }
            GUI.enabled=!Reviewing;
            if(GUI.Button(new Rect(0,192,w,28),state.paused?"Resume":"Pause"))
                Send(state.paused?@"{""op"":""pause"",""value"":false}":@"{""op"":""pause"",""value"":true}");
            if(GUI.Button(new Rect(0,226,w/2-2,26),"Step"))Send(@"{""op"":""step""}");
            if(GUI.Button(new Rect(w/2,226,w/2,26),"Stop"))Send(@"{""op"":""stop""}");
            GUI.enabled=true;
            string[] views={"Map","Follow","Target"};
            for(int i=0;i<3;i++)if(Key(new Rect(i*w/3,262,w/3-1,30),views[i],mode==i))View(i);
            Label(new Rect(0,302,w,22),"SYNC MODE",aqua);
            if(Key(new Rect(0,326,w/2-2,26),"SIM",state.mode=="simulation"))SetMode("simulation");
            if(Key(new Rect(w/2,326,w/2,26),"HYBRID",state.mode=="hybrid"))SetMode("hybrid");
            Label(new Rect(0,358,w,22),"CONTROL AUTHORITY",aqua);
            if(Key(new Rect(0,382,w/3-2,26),"MANUAL",state.control_mode=="manual"))SetControlMode("manual");
            if(Key(new Rect(w/3,382,w/3-2,26),"AUTO",state.control_mode=="autonomous"))SetControlMode("autonomous");
            if(Key(new Rect(2*w/3,382,w/3,26),"PX4",state.control_mode=="px4"))SetControlMode("px4");
            Label(new Rect(0,414,w,22),"TIME SCALE",aqua);
            float[] scales={.5f,1,2,5};
            for(int i=0;i<4;i++)if(Key(new Rect(i*w/4,438,w/4-2,26),scales[i]+"x",Mathf.Approximately(state.time_scale,scales[i])))SetScale(scales[i]);
            Label(new Rect(0,470,w,22),"ENVIRONMENT",aqua);
            if(GUI.Button(new Rect(0,496,w/2-2,25),"Wind +2")&&!Reviewing){var e=state.environment;e.wind_speed=Mathf.Min(20,e.wind_speed+2);SetEnvironment(e);}
            if(GUI.Button(new Rect(w/2,496,w/2,25),"Wave +0.1")&&!Reviewing){var e=state.environment;e.wave_height=Mathf.Min(2,e.wave_height+.1f);SetEnvironment(e);}
            if(GUI.Button(new Rect(0,526,w/2-2,25),"Current +0.5")&&!Reviewing){var e=state.environment;e.current_speed=Mathf.Min(3,e.current_speed+.5f);SetEnvironment(e);}
            if(GUI.Button(new Rect(w/2,526,w/2,25),"Reset Env")&&!Reviewing)SetEnvironment(new EnvironmentState{visibility=565});
            GUI.Label(new Rect(0,556,w,40),$"Wind {state.environment?.wind_speed:F1}  Wave {state.environment?.wave_height:F1}\nCurrent {state.environment?.current_speed:F1}  Vis {state.environment?.visibility:F0} m");
            Label(new Rect(0,604,w,22),"PLATFORMS",aqua);
            int count=0;
            foreach(var b in state.entities)if(Vehicle(b))count++;
            int n=0;
            foreach(var b in state.entities)if(Vehicle(b)&&Key(new Rect(0,634+39*n++,w-19,35),b.kind+"  /  "+b.id,b.id==selected)){
                Select(b); View(1);
            }
            float y=644+count*39;
            foreach(var b in state.entities)if(b.id==selected){
                GUI.Label(new Rect(0,y,w,50),$"N {b.ned[0]:F1}   E {b.ned[1]:F1}   D {b.ned[2]:F1}\n{b.mission}    /    {state.depth:F0} m depth");
                if(GUI.Button(new Rect(0,y+53,w,30),"Capture RGB + range")&&!Reviewing)SaveFrame();
            }
            if(state.telemetry!=null)foreach(var track in state.telemetry){
                GUI.Label(new Rect(0,y+88,w,22),$"MAV {track.system}  age {track.age:F2} s");y+=22;
            }
            float objectY=y+94;
            foreach(var b in state.entities)if(!Vehicle(b)){
                GUI.Label(new Rect(0,objectY,w,20),b.id+" / "+b.kind);objectY+=20;
            }
        }
        GUI.EndScrollView();
        GUI.EndGroup();
        if(state?.prefab=="HelsinkiHarbor"){
            var credit=new Rect(Left+6,Bottom-30,280,25);
            Fill(credit,ink);
            GUI.Label(credit,"  © OpenStreetMap contributors / ODbL");
        }
    }
    void Helm(Body b){
        Fill(new Rect(0,Bottom,Width,78),ink);
        GUI.enabled=!Reviewing;
        float y=Bottom+8;
        GUI.Label(new Rect(14,y,190,26),b.kind+"  /  "+b.id+"   SETPOINT");
        GUI.Label(new Rect(14,y+29,190,25),$"{speed:F1} m/s    {heading:F0} deg");
        float w=(Width-220)/8;
        Rect Slot(int i)=>new Rect(204+i*w,y+8,w-5,42);
        if(GUI.Button(Slot(0),"Left  15°"))DriveStep(b,0,-15,0);
        if(GUI.Button(Slot(1),"Right  15°"))DriveStep(b,0,15,0);
        if(GUI.Button(Slot(2),"Speed  -0.5"))DriveStep(b,-.5f,0,0);
        if(GUI.Button(Slot(3),"Speed  +0.5"))DriveStep(b,.5f,0,0);
        if(b.kind!="USV"){
            if(GUI.Button(Slot(4),"Up  1 m"))DriveStep(b,0,0,1);
            if(GUI.Button(Slot(5),"Down  1 m"))DriveStep(b,0,0,-1);
            GUI.Label(Slot(6),(b.kind=="UAV"?"Alt ":"Depth ")+Mathf.Abs(level).ToString("F1")+" m");
        }else{
            speed=GUI.HorizontalSlider(new Rect(Slot(4).x,y+11,w*2-10,20),speed,0,12);
            heading=GUI.HorizontalSlider(new Rect(Slot(4).x,y+39,w*2-10,20),heading,0,360);
            if(GUI.Button(Slot(6),"Apply"))DriveStep(b,0,0,0);
        }
        GUI.backgroundColor=new Color(1,.38f,.24f);
        if(GUI.Button(Slot(7),"STOP"))DriveStep(b,0,0,0,true);
        GUI.backgroundColor=Color.white;GUI.enabled=true;
    }
    public Packet Latest => state;
    public Transform Locate(string id) => models[id].transform;
    void OnDestroy() { stopped = true; client?.Close(); ReleaseMonitor(); }
}
