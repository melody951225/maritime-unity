using System;
using UnityEditor;
using System.Linq;
using System.Collections.Generic;
using System.Diagnostics;

using System.IO;

using UnityEngine;

public class ScenarioStudio : EditorWindow {
    [Serializable] class StudioEnv {
        public float wind_speed,wind_direction,wave_height,current_speed,current_direction,visibility=565,temperature_c=10,salinity_ppt=35,ph=8;
    }
    [Serializable] class StudioEntity {
        public string id,options,control="manual";
        public string platform,kind;
        public bool inherit;
        public string[] sensors=Array.Empty<string>();
        public float[] ned={0,0,0},path_ne=Array.Empty<float>();
        public float heading,speed,roll,pitch;
    }
    [Serializable] class StudioDocument {
        public float depth=50;
        public double[] origin={30,120};
        public int seed=42;
        public string terrain="harbor",prefab;
        public StudioEnv environment=new StudioEnv();
        public List<StudioEntity> entities=new List<StudioEntity>();
    }
    [SerializeField] StudioDocument doc=new StudioDocument();
    [SerializeField] string key="experiment";
    string message="Drag a resource onto the map. Shift-click to add waypoints.";
    string[] profiles,worlds;
    string[] terrains={"harbor","offshore","underwater","islands","custom"};
    int selectedIndex=-1;
    float span=320;
    Vector2 left,right,center;
    bool dragging;
    static string Root=>Path.GetFullPath(Path.Combine(Application.dataPath,"../.."));
    StudioEntity Active=>selectedIndex>=0 && selectedIndex<doc.entities.Count?doc.entities[selectedIndex]:null;

    [MenuItem("Maritime/Scenario Studio")]
    static void ShowStudio(){
        var win=GetWindow<ScenarioStudio>("Scenario Studio");
        win.minSize=new Vector2(920,540);
        win.Refresh();
    }
    void OnEnable(){
        Refresh();
        SceneView.duringSceneGui+=SceneHandles;
    }
    void OnDisable(){SceneView.duringSceneGui-=SceneHandles;}
    readonly Dictionary<string,SensorDefaults> defaultsByProfile=new Dictionary<string,SensorDefaults>();
    void Refresh(){
        defaultsByProfile.Clear();
        worlds=Directory.GetFiles(Path.Combine(Root,"worlds"),"*.json").Select(Path.GetFileNameWithoutExtension).OrderBy(x=>x).ToArray();
        string dir=Path.Combine(Root,"platforms");
        profiles=Directory.GetFiles(dir,"*.json",SearchOption.AllDirectories)
            .Select(x=>x.Substring(dir.Length+1).Replace('\\','/').Replace(".json","")).OrderBy(x=>x).ToArray();
    }
    static string Run(string op,string name,string input=null){
        if(!System.Text.RegularExpressions.Regex.IsMatch(name,@"\A[A-Za-z0-9_-]{1,48}\z"))
            throw new InvalidDataException("Use 1-48 letters, digits, _ or -");
        var info=new ProcessStartInfo(Environment.GetEnvironmentVariable("SEA_PYTHON")??"python3","studio.py "+op+" "+name){
            WorkingDirectory=Root,UseShellExecute=false,RedirectStandardInput=true,
            RedirectStandardOutput=true,RedirectStandardError=true,CreateNoWindow=true
        };
        using(var p=Process.Start(info)){
            var output=p.StandardOutput.ReadToEndAsync();
            var errors=p.StandardError.ReadToEndAsync();
            if(input!=null)p.StandardInput.Write(input);
            p.StandardInput.Close();
            if(!p.WaitForExit(15000)){p.Kill();throw new TimeoutException("Studio validation timed out");}
            if(p.ExitCode!=0)throw new InvalidDataException(errors.Result.Trim());
            return output.Result.Trim();
        }
    }
    public static void VerifyRoundTrip(string name){
        var data=JsonUtility.FromJson<StudioDocument>(Run("open",name));
        Run("check",name,JsonUtility.ToJson(data));
    }
    void Action(string op,string name){
        try{
            if(op!="open" && !string.IsNullOrEmpty(doc.prefab) && !Resources.Load<GameObject>("Worlds/"+doc.prefab) && !(doc.prefab=="HelsinkiHarbor" && SurveyModels.Exists(doc.prefab)))
                throw new InvalidDataException("Missing Worlds/"+doc.prefab);
            if(op=="open"){
                doc=JsonUtility.FromJson<StudioDocument>(Run(op,name));
                key=name; selectedIndex=0;message="Loaded "+key;
            }else{
                if(op=="save" && worlds.Contains(name) && !EditorUtility.DisplayDialog("Replace scene?",name+".json","Replace","Cancel"))return;
                message=Run(op,name,JsonUtility.ToJson(doc));
                Refresh();
            }
        }catch(Exception ex){message=ex.Message;}
    }
    void Add(string resource,Vector2 point){
        string kind=resource.Contains("/")?resource.Split('/')[0]:resource;
        int n=1;
        while(doc.entities.Any(x=>x.id==kind+"_"+n))n++;
        var e=new StudioEntity{id=kind+"_"+n,options="{}",inherit=true,
            ned=new[]{point.y,point.x,kind=="uav"?-20f:kind=="uuv"?Mathf.Min(doc.depth,8):0}};
        if(resource.Contains("/"))e.platform=resource;
        else {
            e.kind=kind;
            e.options=kind=="target"?@"{""model"":""Targets/Buoy"",""radius"":1}":
                @"{""model"":""Obstacles/BridgePier"",""collision"":{""type"":""cylinder"",""radius"":2,""height"":16}}";
        }
        doc.entities.Add(e);selectedIndex=doc.entities.Count-1;
    }
    string pressed;
    void Resource(string name){
        var r=EditorGUILayout.GetControlRect();
        var ev=Event.current;
        if(ev.type==EventType.MouseDown && r.Contains(ev.mousePosition))pressed=name;
        if(pressed==name&&ev.type==EventType.MouseDrag){
            GUIUtility.hotControl=0;pressed=null;
            DragAndDrop.PrepareStartDrag();
            DragAndDrop.SetGenericData("marine",name);
            DragAndDrop.StartDrag(name);ev.Use();
        }
        if(ev.rawType==EventType.MouseUp)pressed=null;
        if(GUI.Button(r,"+  "+name,EditorStyles.miniButton))Add(name,center);
    }
    void OnGUI(){
        EditorGUIUtility.labelWidth=95;
        GUILayout.BeginHorizontal(EditorStyles.toolbar);
        if(GUILayout.Button("New",EditorStyles.toolbarButton)){doc=new StudioDocument();key="experiment";selectedIndex=-1;}
        if(GUILayout.Button("Refresh",EditorStyles.toolbarButton))Refresh();
        key=EditorGUILayout.TextField(key,GUILayout.Width(165));
        if(GUILayout.Button("Open",EditorStyles.toolbarButton))Action("open",key);
        if(GUILayout.Button("Check",EditorStyles.toolbarButton))Action("check",key);
        if(GUILayout.Button("Save",EditorStyles.toolbarButton))Action("save",key);
        var view=FindObjectOfType<SeaView>();
        using(new EditorGUI.DisabledScope(!view||view.Reviewing||!worlds.Contains(key))){
            if(GUILayout.Button("Run saved",EditorStyles.toolbarButton))
                view.Send(JsonUtility.ToJson(new Load{world=key}));
        }
        GUILayout.FlexibleSpace();
        if(GUILayout.Button("Import world",EditorStyles.toolbarButton))ImportWorld();
        GUILayout.EndHorizontal();
        EditorGUILayout.HelpBox(message,MessageType.Info);
        GUILayout.BeginHorizontal();
        left=GUILayout.BeginScrollView(left,GUILayout.Width(195));
        GUILayout.Label("SCENES",EditorStyles.boldLabel);
        foreach(var w in worlds)if(GUILayout.Button(w))Action("open",w);
        GUILayout.Label("RESOURCE LIBRARY",EditorStyles.boldLabel);
        foreach(var p in profiles)Resource(p);
        Resource("obstacle");Resource("target");
        GUILayout.Label("OBJECTS",EditorStyles.boldLabel);
        for(int i=0;i<doc.entities.Count;i++)
            if(GUILayout.Toggle(i==selectedIndex,doc.entities[i].id,"Button"))selectedIndex=i;
        GUILayout.EndScrollView();
        GUILayout.BeginVertical();
        span=EditorGUILayout.Slider("Span (m)",span,20,4000);
        center=EditorGUILayout.Vector2Field("Center   E / N",center);
        Map(GUILayoutUtility.GetRect(220,220,GUILayout.ExpandWidth(true),GUILayout.ExpandHeight(true)));
        GUILayout.EndVertical();
        right=GUILayout.BeginScrollView(right,GUILayout.Width(310));
        Inspector();
        GUILayout.EndScrollView();
        GUILayout.EndHorizontal();
    }
    [Serializable] class Load { public string op="load",world; }
    void Map(Rect r){
        GUI.BeginGroup(r);
        r.position=Vector2.zero;
        EditorGUI.DrawRect(r,new Color(.03f,.12f,.19f));
        float scale=Mathf.Max(1,Mathf.Min(r.width,r.height))/span;
        Vector2 Pixel(float n,float e)=>r.center+new Vector2(e-center.x,center.y-n)*scale;
        var ev=Event.current;
        var m=ev.mousePosition;
        var p=center+Vector2.Scale(m-r.center,new Vector2(1,-1))/scale;
        if(r.Contains(m)){
            if((ev.type==EventType.DragUpdated||ev.type==EventType.DragPerform)&&DragAndDrop.GetGenericData("marine") is string resource){
                DragAndDrop.visualMode=DragAndDropVisualMode.Copy;
                if(ev.type==EventType.DragPerform){DragAndDrop.AcceptDrag();Add(resource,p);}
                ev.Use();
            }
            if(ev.type==EventType.MouseDown){
                if(ev.shift&&Active!=null){
                    Active.path_ne=(Active.path_ne??Array.Empty<float>()).Concat(new[]{p.y,p.x}).ToArray();
                    Active.control="route";
                }else{
                    selectedIndex=doc.entities.FindLastIndex(x=>Vector2.Distance(Pixel(x.ned[0],x.ned[1]),m)<10);
                    dragging=Active!=null;
                }
                ev.Use();
            }
            if(dragging&&ev.type==EventType.MouseDrag&&Active!=null){
                Active.ned[0]=p.y; Active.ned[1]=p.x;ev.Use();
            }
        }
        if(ev.rawType==EventType.MouseUp)dragging=false;
        if(ev.type==EventType.Repaint){
            Handles.BeginGUI();
            Handles.color=new Color(.14f,.3f,.37f);
            for(int i=-5;i<=5;i++){
                float a=i*span*scale/10;
                Handles.DrawLine(new Vector3(r.center.x+a,0),new Vector3(r.center.x+a,r.height));
                Handles.DrawLine(new Vector3(0,r.center.y+a),new Vector3(r.width,r.center.y+a));
            }
            foreach(var e in doc.entities){
                var pos=Pixel(e.ned[0],e.ned[1]);
                Handles.color=e==Active?Color.yellow:e.kind=="obstacle"?Color.gray:Color.cyan;
                Handles.DrawSolidDisc(pos,Vector3.forward,5);
                GUI.Label(new Rect(pos.x+6,pos.y-10,142,22),e.id,EditorStyles.whiteLabel);
                for(int i=0;i+1<(e.path_ne?.Length??0);i+=2){
                    var next=Pixel(e.path_ne[i],e.path_ne[i+1]);
                    Handles.DrawLine(pos,next);Handles.DrawWireDisc(next,Vector3.forward,4);pos=next;
                }
            }
            Handles.EndGUI();
        }
        GUI.Label(new Rect(8,6,300,24),"N ↑    E →     Shift + click   /   waypoint",EditorStyles.whiteLabel);
        GUI.EndGroup();
    }
    void Inspector(){
        var e=Active;
        if(e==null){
            EditorGUILayout.LabelField("Select a map object to edit it.",EditorStyles.boldLabel);
            TerrainControls();
            return;
        }
        GUILayout.Label("OBJECT PARAMETERS",EditorStyles.boldLabel);
        e.id=EditorGUILayout.TextField("ID",e.id);
        int profile=Array.IndexOf(profiles,e.platform);
        if(profile>=0){
            int next=EditorGUILayout.Popup("Platform",profile,profiles);
            e.platform=profiles[next];e.kind=null;
            try{
                if(!defaultsByProfile.TryGetValue(e.platform,out var defaults)){
                    var sensorJson=File.ReadAllText(Path.Combine(Root,"platforms",e.platform+".json"));
                    defaults=JsonUtility.FromJson<SensorDefaults>(sensorJson);
                    if(defaults==null)throw new InvalidDataException("Empty profile");
                    defaultsByProfile[e.platform]=defaults;
                }
                if(e.inherit)e.sensors=defaults.sensors??Array.Empty<string>();
            }catch(Exception ex){EditorGUILayout.HelpBox(ex.Message,MessageType.Error);}
            e.inherit=EditorGUILayout.Toggle("Use library sensors",e.inherit);
        }else e.kind=EditorGUILayout.TextField("Kind",e.kind??"obstacle");
        Vector3 pose=new Vector3(e.ned[0],e.ned[1],e.ned[2]);
        pose=EditorGUILayout.Vector3Field("NED / metres",pose);
        e.ned=new[]{pose.x,pose.y,pose.z};
        e.roll=EditorGUILayout.FloatField("Roll / deg",e.roll);
        e.pitch=EditorGUILayout.FloatField("Pitch / deg",e.pitch);
        e.heading=EditorGUILayout.FloatField("Heading / deg",e.heading);
        e.speed=EditorGUILayout.FloatField("Speed / m/s",e.speed);
        e.control=EditorGUILayout.Popup("Control",e.control=="route"?1:0,new[]{"manual","route"})==0?"manual":"route";
        using(new EditorGUILayout.HorizontalScope()){
            if(GUILayout.Button("Add waypoint at pose")){
                e.path_ne=(e.path_ne??Array.Empty<float>()).Concat(new[]{e.ned[0],e.ned[1]}).ToArray();
                e.control="route";
            }
            if(GUILayout.Button("Clear route")){e.path_ne=Array.Empty<float>();e.control="manual";}
        }
        for(int i=0;i+1<(e.path_ne?.Length??0);i+=2){
            var point=EditorGUILayout.Vector2Field("Waypoint "+(i/2+1)+"   N / E",new Vector2(e.path_ne[i],e.path_ne[i+1]));
            e.path_ne[i]=point.x;e.path_ne[i+1]=point.y;
        }
        if(profile>=0&&GUILayout.Button("Import platform model"))
            ImportPlatform();
        using(new EditorGUI.DisabledScope(profile<0 && (e.kind=="obstacle"||e.kind=="target"))){
        GUILayout.Label("Installed sensors",EditorStyles.miniBoldLabel);
        e.sensors??=Array.Empty<string>();
        foreach(string sensor in new[]{"gps","imu","radar","sonar","dvl","lidar","sidescan"}){
            bool enabled=Array.IndexOf(e.sensors,sensor)>=0;
            bool next=EditorGUILayout.ToggleLeft(sensor.ToUpperInvariant(),enabled);
            if(next!=enabled){
                var items=new List<string>(e.sensors);
                if(next)items.Add(sensor);else items.Remove(sensor);
                e.sensors=items.ToArray();e.inherit=false;
            }
        }
        }
        GUILayout.Label("Collision, visual model and perception JSON",EditorStyles.miniBoldLabel);
        e.options=EditorGUILayout.TextArea(e.options??"{}",GUILayout.MinHeight(110));
        using(new EditorGUILayout.HorizontalScope()){
            if(GUILayout.Button("Duplicate")){
                var clone=JsonUtility.FromJson<StudioEntity>(JsonUtility.ToJson(e));
                clone.id+="_copy";clone.ned=(float[])e.ned.Clone();clone.ned[0]+=8;
                for(int i=0;i<(clone.path_ne?.Length??0);i+=2)clone.path_ne[i]+=8;
                doc.entities.Add(clone);selectedIndex=doc.entities.Count-1;
            }
            if(GUILayout.Button("Delete")){doc.entities.RemoveAt(selectedIndex);selectedIndex=-1;}
        }
        TerrainControls();
    }
    [Serializable] class SensorDefaults{public string model;public string[] sensors=Array.Empty<string>();}
    void TerrainControls(){
        GUILayout.Space(8);GUILayout.Label("SCENE / EXPERIMENT",EditorStyles.boldLabel);
        int t=Array.IndexOf(terrains,doc.terrain);
        doc.terrain=terrains[EditorGUILayout.Popup("Terrain",Mathf.Max(0,t),terrains)];
        doc.prefab=EditorGUILayout.TextField("World prefab",doc.prefab??"");
        if(GUILayout.Button("Sync world BoxColliders"))ExtractBoxes(Resources.Load<GameObject>("Worlds/"+doc.prefab));
        doc.depth=EditorGUILayout.FloatField("Depth / m",doc.depth);
        doc.seed=EditorGUILayout.IntField("Seed",doc.seed);
        doc.origin[0]=EditorGUILayout.DoubleField("Latitude",doc.origin[0]);
        doc.origin[1]=EditorGUILayout.DoubleField("Longitude",doc.origin[1]);
        doc.environment.temperature_c=EditorGUILayout.FloatField("Temperature (C)",doc.environment.temperature_c);
        doc.environment.salinity_ppt=EditorGUILayout.FloatField("Salinity (ppt)",doc.environment.salinity_ppt);
        doc.environment.ph=EditorGUILayout.FloatField("pH",doc.environment.ph);
        doc.environment.wind_speed=EditorGUILayout.FloatField("Wind speed",doc.environment.wind_speed);
        doc.environment.wind_direction=EditorGUILayout.FloatField("Wind direction",doc.environment.wind_direction);
        doc.environment.wave_height=EditorGUILayout.FloatField("Wave height",doc.environment.wave_height);
        doc.environment.current_speed=EditorGUILayout.FloatField("Current speed",doc.environment.current_speed);
        doc.environment.current_direction=EditorGUILayout.FloatField("Current direction",doc.environment.current_direction);
        doc.environment.visibility=EditorGUILayout.FloatField("Visibility",doc.environment.visibility);
    }
    void ImportWorld()=>Import(true);
    void ImportPlatform()=>Import(false);
    void Import(bool world){
        string source=EditorUtility.OpenFilePanelWithFilters("Import model","",new[]{"Model","fbx,obj,dae,prefab"});
        if(string.IsNullOrEmpty(source))return;
        try{
            string name=Path.GetFileNameWithoutExtension(source).Replace(' ','_');
            if(!world){
                var path=Path.Combine(Root,"platforms",Active.platform+".json");
                name=JsonUtility.FromJson<SensorDefaults>(File.ReadAllText(path)).model;
            }
            if(string.IsNullOrEmpty(name)||name.Length>160||name.Split('/').Any(x=>
                !System.Text.RegularExpressions.Regex.IsMatch(x,@"\A[A-Za-z0-9_-]{1,48}\z")))
                throw new InvalidDataException("Use ASCII letters, digits, - and _ in model names.");
            var dest="Assets/Resources/"+(world?"Worlds/":"Models/")+name+".prefab";
            var asset=FileUtil.GetProjectRelativePath(source);
            if(string.IsNullOrEmpty(asset)){
                if(Path.GetExtension(source).ToLowerInvariant()==".prefab")
                    throw new InvalidDataException("Import the prefab and dependencies into Assets first.");
                Directory.CreateDirectory("Assets/MarineImports");
                AssetDatabase.Refresh();
                asset=AssetDatabase.GenerateUniqueAssetPath("Assets/MarineImports/"+Path.GetFileName(source));
                File.Copy(source,asset);
            }
            Directory.CreateDirectory(Path.GetDirectoryName(dest));
            AssetDatabase.Refresh();
            var model=AssetDatabase.LoadAssetAtPath<GameObject>(asset);
            if(!model)throw new InvalidDataException("Unity could not import "+asset);
            if(asset!=dest){
                if(File.Exists(dest)&&!EditorUtility.DisplayDialog("Replace model?",dest,"Replace","Cancel"))return;
                var instance=Instantiate(model);
                try{
                    instance.name=Path.GetFileNameWithoutExtension(dest);
                    if(!PrefabUtility.SaveAsPrefabAsset(instance,dest))throw new IOException("Cannot create "+dest);
                }finally{DestroyImmediate(instance);}
            }
            if(world){doc.prefab=name;doc.terrain="custom";}
            message="Imported "+dest;
        }catch(Exception ex){message=ex.Message;}
    }
    [Serializable] class ProxyOptions{
        public bool embedded=true;
        public SeaView.CollisionData collision;
    }
    public static void VerifyPort(){
        var temp=CreateInstance<ScenarioStudio>();
        var go=new GameObject("Synthetic quay");
        try{
            go.transform.SetPositionAndRotation(new Vector3(14,-2,80),Quaternion.Euler(0,35,0));
            go.AddComponent<BoxCollider>().size=new Vector3(4,12,22);
            temp.ExtractBoxes(go);
            var e=temp.doc.entities.Single();
            if(e.ned[1]!=14||e.ned[0]!=80||e.ned[2]!=2||Mathf.Abs(e.heading-35)>.001f)
                throw new InvalidDataException("World import NED mismatch");
            Run("check","test_port",JsonUtility.ToJson(temp.doc));
        }finally{DestroyImmediate(go);DestroyImmediate(temp);}
    }
    void ExtractBoxes(GameObject asset){
        if(!asset){message="Select a world prefab first.";return;}
        var boxes=asset.GetComponentsInChildren<BoxCollider>();
        var entries=new List<StudioEntity>();
        foreach(var b in boxes){
            if(!b.enabled || b.isTrigger)continue;
            var t=b.transform;
            if(Vector3.Dot(t.up,Vector3.up)<.99999f){message="Use upright BoxColliders: "+t.name;return;}
            var size=Vector3.Scale(b.size,t.lossyScale);
            var pos=t.TransformPoint(b.center);
            var c=new SeaView.CollisionData{type="box",length=Mathf.Abs(size.z),width=Mathf.Abs(size.x),
                height=Mathf.Abs(size.y),offset=new float[3]};
            entries.Add(new StudioEntity{id="port_box_"+entries.Count,kind="obstacle",heading=t.eulerAngles.y,
                ned=new[]{pos.z,pos.x,-pos.y},options=JsonUtility.ToJson(new ProxyOptions{collision=c},true)});
        }
        if(entries.Count==0){message="Add upright BoxColliders to the world prefab first.";return;}
        if(doc.entities.Any(x=>x.id.StartsWith("port_box_")) &&
            !EditorUtility.DisplayDialog("Rebuild port geometry?","Replace all port_box_ entries?","Replace","Cancel"))return;
        doc.entities.RemoveAll(x=>x.id.StartsWith("port_box_"));
        doc.entities.AddRange(entries);selectedIndex=-1;
        message="Imported "+entries.Count+" static proxies. Check and save the scene.";
    }
    void SceneHandles(SceneView view){
        var e=Active;if(e==null||!hasFocus && !view.hasFocus)return;
        var pos=new Vector3(e.ned[1],-e.ned[2],e.ned[0]);
        EditorGUI.BeginChangeCheck();
        var moved=Handles.PositionHandle(pos,Quaternion.Euler(0,e.heading,0));
        if(EditorGUI.EndChangeCheck()){
            e.ned[0]=moved.z;e.ned[1]=moved.x;e.ned[2]=-moved.y;Repaint();
        }
        Handles.Label(moved+Vector3.up*1.2f,e.id+"  /  NED "+e.ned[0].ToString("F1")+", "+e.ned[1].ToString("F1")+", "+e.ned[2].ToString("F1"));
    }
}
