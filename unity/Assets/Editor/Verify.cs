using UnityEditor;
using UnityEngine;
using System.Linq;
public static class Verify {
    static double start;
    static int phase, stage;
    static double until;
    public static void Run(){
        foreach(var name in new[]{"harbor","islands","offshore","underwater","helsinki_harbor"})ScenarioStudio.VerifyRoundTrip(name);
        ScenarioStudio.VerifyPort();
        Debug.Log("STUDIO_CHECK 5 round trips");
        SessionState.SetBool("checking",true);
        EditorApplication.EnterPlaymode();
    }
    [InitializeOnLoadMethod] static void Setup(){
        if(!SessionState.GetBool("checking",false)) return;
        start=EditorApplication.timeSinceStartup;
        EditorApplication.update+=Check;
    }
    static void Check(){
        if(EditorApplication.timeSinceStartup-start>40){EditorApplication.Exit(2);return;}
        var view=Object.FindObjectOfType<SeaView>();
        if(!view || view.Latest==null)return;
        var state=view.Latest;
        if(System.Environment.GetEnvironmentVariable("SEA_MAVLINK")=="1" && (state.telemetry==null || state.telemetry.Length==0))return;
        if(stage<5){
            var boat=state.entities.First(b=>b.id=="boat");
            if(stage==0 && boat.samples.Any(s=>s.sensor=="gps"&&s.pairs.Length==6)){
                view.Toggle("gps",false);
                stage++;
            }else if(stage==1 && boat.disabled.Contains("gps") && !boat.samples.Any(s=>s.sensor=="gps")){
                view.Toggle("gps",true);
                stage++;
            }else if(stage==2 && boat.samples.Any(s=>s.sensor=="gps")){
                var path=view.ExportData();
                if(path==null || !System.IO.File.ReadAllText(path+".csv").Contains(",gps,")){ EditorApplication.Exit(5);return; }
                view.Review(path+".jsonl");
                if(!view.Reviewing){EditorApplication.Exit(6);return;}
                view.Toggle("gps",false);
                until=EditorApplication.timeSinceStartup+.6;
                stage++;
            }else if(stage==3 && EditorApplication.timeSinceStartup>until){
                view.ResumeLive();
                stage++;
            }else if(stage==4){
                if(boat.disabled.Contains("gps")){EditorApplication.Exit(7);return;}
                Debug.Log("MONITOR_CHECK toggle export replay live");
                stage++;
            }
            return;
        }
        var names=new[]{"harbor","offshore","islands","underwater","helsinki_harbor","harbor"};
        string expected=names[phase];
        if(state.world!=expected)return;
        if(state.entities.Length!=new[]{17,5,12,10,41,17}[phase]) {EditorApplication.Exit(3);return;}
        foreach(var b in state.entities){
            var root=view.Locate(b.id);
            if(root.GetComponentsInChildren<Collider>().Count(c=>c.enabled && c.gameObject.layer==SeaView.ProxyLayer)!=1){
                Debug.LogError("Missing proxy "+b.id);EditorApplication.Exit(8);return;
            }
            var p=root.position;
            if(Vector3.Distance(p,new Vector3(b.ned[1],-b.ned[2],b.ned[0]))>.001f){EditorApplication.Exit(4);return;}
        }
        if(expected=="helsinki_harbor"){
            if(state.tick<130)return;
            if(!state.entities.First(e=>e.id=="wamv").samples.Any(s=>s.sensor=="sidescan" && s.image_row?.Max()>0)){
                EditorApplication.Exit(10);return;
            }
            if(!GameObject.Find("HelsinkiHarbor/HelsinkiHarbor") ||
               !view.Locate("wamv").Find("WamV") || !view.Locate("blue").Find("BlueROV2") ||
               !view.Locate("x500").Find("X500") ||
               !state.entities.First(e=>e.id=="blue").samples.Any(s=>s.sensor=="sidescan" && s.image_row?.Length==256 && s.image_row.Max()>0) ||
               !state.entities.First(e=>e.id=="wamv").samples.Any(s=>s.sensor=="radar" && s.rotation_period_s>0)){
                Debug.LogError("Survey assets or sensor data missing");EditorApplication.Exit(9);return;
            }
        }
        view.SaveFrame();
        foreach(int mode in new[]{1,2}){
            var cam=view.View(mode);
            var old=RenderTexture.active;
            var rt=RenderTexture.GetTemporary(1280,720,24,RenderTextureFormat.ARGB32,RenderTextureReadWrite.Default,4);
            cam.targetTexture=rt;
            cam.Render();
            RenderTexture.active=rt;
            var img=new Texture2D(1280,720,TextureFormat.RGB24,false);
            img.ReadPixels(new Rect(0,0,1280,720),0,0);
            img.Apply();
            System.IO.File.WriteAllBytes(Application.dataPath+"/../../.work/"+state.world+mode+".png",img.EncodeToPNG());
            Object.Destroy(img);
            RenderTexture.active=old;
            cam.targetTexture=null;
            RenderTexture.ReleaseTemporary(rt);
        }
        Debug.Log("SEA_CHECK "+state.world+" "+state.entities.Length);
        if(++phase==names.Length){
            SessionState.SetBool("checking",false);
            EditorApplication.update-=Check;
            EditorApplication.Exit(0);
        } else view.Send("{\"op\":\"load\",\"world\":\""+names[phase]+"\"}");
    }
}
