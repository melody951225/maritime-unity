using UnityEditor;
using UnityEngine;
using System.Linq;
public static class Verify {
    static double start;
    static int phase;
    public static void Run(){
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
        string expected=phase==1?"offshore":"harbor";
        if(state.world!=expected)return;
        if(state.entities.Length!=(phase==1?4:6)) {EditorApplication.Exit(3);return;}
        foreach(var b in state.entities){
            var p=view.Locate(b.id).position;
            if(Vector3.Distance(p,new Vector3(b.ned[1],-b.ned[2],b.ned[0]))>.001f){EditorApplication.Exit(4);return;}
        }
        view.SaveFrame();
        Debug.Log("SEA_CHECK "+state.world+" "+state.entities.Length);
        if(++phase==3){
            SessionState.SetBool("checking",false);
            EditorApplication.update-=Check;
            EditorApplication.Exit(0);
        } else view.Send(phase==1?"{\"op\":\"load\",\"world\":\"offshore\"}":"{\"op\":\"load\",\"world\":\"harbor\"}");
    }
}
