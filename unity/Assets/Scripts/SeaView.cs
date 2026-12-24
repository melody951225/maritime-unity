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
    [Serializable] public class Hit { public string target; public float range,azimuth,true_range,true_azimuth; }
    [Serializable] public class Sample {
        public string sensor;
        public int tick,num_satellites;
        public bool bottom_lock;
        public float fov;
        public Pair[] pairs;
        public Hit[] detections;
    }
    [Serializable] public class Body {
        public string id, kind, mission;
        public float[] ned, rpy_deg;
        public float radius, speed_cmd, heading_cmd;
        public Sample[] samples;
        public string[] devices,disabled;
    }
    [Serializable] public class Track { public int system; public float[] ned; public float age; }
    readonly Dictionary<int, GameObject> external = new Dictionary<int,GameObject>();
    [Serializable] public class Packet {
        public string type, world, error;
        public bool ok, paused;
        public int generation, tick;
        public float time, depth;
        public double elapsed;
        public Body[] entities;
        public Track[] telemetry;
    }
    [Serializable] class Drive {
        public string op = "drive", id;
        public float speed, heading;
    }
    readonly Dictionary<string, GameObject> models = new Dictionary<string, GameObject>();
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
                cam.transform.position=obj.position-obj.forward*11+Vector3.up*5;
                cam.transform.LookAt(obj.position+obj.forward*5);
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
            resetScene=false;
            models.Clear();
            selected = null;
            status = "Connected";
            coast.Load(msg.world);
            floor.transform.position = Vector3.down * (msg.depth + .5f);
        }
        state = msg;
        sea.UpdateSea(msg.time,msg.world=="harbor");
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
                go = Resources.Load<GameObject>("Models/" + b.kind);
                if (go) go = Instantiate(go, transform);
                else {
                    Color tint = b.kind == "USV" ? Color.cyan : b.kind == "UAV" ? Color.white :
                        b.kind == "UUV" ? Color.yellow : b.kind == "target" ? Color.red : Color.gray;
                    go = coast.Model(b,tint);
                    
                }
                models.Add(b.id, go);
                if (selected == null && Vehicle(b)) Select(b);
            }
            var a = b.rpy_deg;
            go.transform.SetPositionAndRotation(new Vector3(b.ned[1], -b.ned[2], b.ned[0]),
                Quaternion.Euler(0,a[2],0) * Quaternion.Euler(-a[1],0,0) * Quaternion.Euler(0,0,-a[0]));
        }
        View(mode);
    }

    bool Vehicle(Body b) => b.kind == "USV" || b.kind == "UAV" || b.kind == "UUV";
    void Select(Body b) { selected = b.id; speed = b.speed_cmd; heading = b.heading_cmd; }
    public void Send(string json) {
        if (Reviewing) return;
        try {
            byte[] data = Encoding.UTF8.GetBytes(json + "\n");
            client.GetStream().Write(data, 0, data.Length);
        } catch (Exception e) { status = e.Message; }
    }
    public void SaveFrame(){
        string folder=System.IO.Path.Combine(Application.dataPath,"../../.work/images");
        string name=$"{state.world}-{state.generation}-{state.tick}-{selected}";
        Capture.Save(Locate(selected),System.IO.Path.Combine(folder,name));
        File.WriteAllText(System.IO.Path.Combine(folder,name+".json"),JsonUtility.ToJson(state));
        status="Saved "+name;
    }
    void Controls() {
        GUILayout.BeginArea(new Rect(12,12,210,Height-80), GUI.skin.box);
        GUILayout.Label(status);
        if (state != null) {
            GUILayout.Label($"{state.world}   {state.time:F1} s   {state.depth} m depth");
            if(state.telemetry!=null) foreach(var track in state.telemetry)
                GUILayout.Label($"MAV {track.system}   age {track.age:F2} s");
            GUILayout.BeginHorizontal();
            if(GUILayout.Button("Map")) View(0);
            if(GUILayout.Button("Follow")) View(1);
            if(GUILayout.Button("Target")) View(2);
            GUILayout.EndHorizontal();
            GUILayout.BeginHorizontal();
            GUI.enabled=!Reviewing;
            if (GUILayout.Button("Harbor")) Send("{\"op\":\"load\",\"world\":\"harbor\"}");
            if (GUILayout.Button("Offshore")) Send("{\"op\":\"load\",\"world\":\"offshore\"}");
            GUILayout.EndHorizontal();
            if (GUILayout.Button(state.paused ? "Resume" : "Pause"))
                Send(state.paused ? "{\"op\":\"pause\",\"value\":false}" : "{\"op\":\"pause\",\"value\":true}");
            GUI.enabled=true;
            foreach (var b in state.entities)
                if (Vehicle(b) && GUILayout.Button(b.kind + " / " + b.id)) Select(b);
            foreach (var b in state.entities) {
                if (b.id != selected) continue;
                GUILayout.Label($"{selected}  N {b.ned[0]:F1}  E {b.ned[1]:F1}  D {b.ned[2]:F1}");
                GUILayout.Label(b.mission ?? "manual");
                GUI.enabled=!Reviewing;
                GUILayout.Label($"Speed {speed:F1} m/s");
                speed = GUILayout.HorizontalSlider(speed,0,12);
                GUILayout.Label($"Heading {heading:F0} deg");
                heading = GUILayout.HorizontalSlider(heading,0,360);
                if (GUILayout.Button("Apply")) Send(JsonUtility.ToJson(new Drive { id=selected, speed=speed, heading=heading }));
                if (GUILayout.Button("Capture RGB + range")) SaveFrame();
                GUI.enabled=true;
            }
        }
        GUILayout.EndArea();
    }
    public Packet Latest => state;
    public Transform Locate(string id) => models[id].transform;
    void OnDestroy() { stopped = true; client?.Close(); ReleaseMonitor(); }
}
