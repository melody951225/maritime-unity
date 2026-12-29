using UnityEngine;
using System.Collections.Generic;

public partial class Coast : MonoBehaviour {
    readonly Dictionary<Color, Material> palette = new Dictionary<Color, Material>();
    readonly Color sand = new Color(.79f,.68f,.48f), pine = new Color(.18f,.42f,.34f);
    GameObject region;
    public GameObject Part(Transform parent,string label,PrimitiveType type, Vector3 p, Vector3 size,Color color) {
        GameObject go = GameObject.CreatePrimitive(type);
        go.name = label;
        go.transform.SetParent(parent,false);
        go.transform.localPosition = p;
        go.transform.localScale = size;
        var mat=Paint(color);
        go.GetComponent<Renderer>().sharedMaterial = mat;
        return go;
    }
    Material Paint(Color c){
        if(!palette.TryGetValue(c,out Material mat)){
            mat=new Material(Shader.Find("Standard"));
            mat.color=c;
            mat.SetFloat("_Glossiness",c==glass?.78f:.25f);
            palette.Add(c,mat);
        }
        return mat;
    }
    public bool imported;
    public void Load(string world,string terrain) {
        RenderSettings.fogColor=terrain=="underwater"?new Color(.035f,.23f,.29f):new Color(.77f,.85f,.91f);
        if(region) { region.SetActive(false); Destroy(region); }
        region = new GameObject(world);
        region.transform.SetParent(transform);
        var root = region.transform;
        var prefab = Resources.Load<GameObject>("Worlds/"+world);
        imported=prefab!=null || (world=="HelsinkiHarbor" && SurveyModels.Build(world,root));
        if(prefab) {
            var instance=Instantiate(prefab,root);
            SeaView.VisualOnly(instance);
            return;
        }
    }
    public GameObject Model(SeaView.Body b,Color c) {
        var body=new GameObject(b.id);
        body.transform.SetParent(transform);
        body.transform.localScale=Vector3.one*b.radius;
        var t=body.transform;
        if(b.model=="USV/Catamaran_01"){
            for(int side=-1;side<=1;side+=2){
                var hull=new GameObject("Pontoon").transform;
                hull.SetParent(t,false);
                hull.localPosition=Vector3.right*side*.32f;
                hull.localScale=new Vector3(.55f,1,1);
                Hull(hull,-.17f,.17f,.6f,1,orange);
            }
            Box(t,Vector3.up*.18f,new Vector3(.88f,.07f,1.43f),ivory);
            Box(t,Vector3.up*.28f,new Vector3(.51f,.16f,.65f),navy);
            Box(t,Vector3.up*.38f,new Vector3(.55f,.05f,.7f),ivory);
            Rod(t,Vector3.up*.4f,Vector3.up*.68f,.04f,rubber);
            Box(t,Vector3.up*.68f,new Vector3(.4f,.05f,.07f),orange);
        } else if(b.model=="UUV/ROV_01"){
            Box(t,Vector3.up*.22f,new Vector3(1,.21f,1.2f),orange);
            Box(t,Vector3.zero,new Vector3(.6f,.38f,.95f),navy);
            for(int i=-1;i<=1;i+=2){
                Box(t,new Vector3(i*.45f,-.11f,0),new Vector3(.08f,.6f,1.2f),ivory);
                for(int j=-1;j<=1;j+=2)Rod(t,new Vector3(i*.34f,0,j*.38f),new Vector3(i*.34f,0,j*.64f),.28f,rubber);
            }
        } else if(b.kind=="UAV"){
            Drone(t);
            if(b.model=="UAV/Hexacopter_01")for(int i=-1;i<=1;i+=2){
                var hub=Vector3.forward*i*.85f;
                Rod(t,Vector3.zero,hub,.08f,navy);
                Rod(t,hub,hub+Vector3.up*.15f,.16f,rubber);
                Box(t,hub+Vector3.up*.15f,new Vector3(.64f,.02f,.06f),rubber);
            }
        } else if(b.kind=="obstacle"){
            if(b.model=="Obstacles/Pier"||b.id=="dock") Pier(t);
            else if(b.model=="Obstacles/Quay")Box(t,Vector3.zero,new Vector3(70,5,210),new Color(.46f,.45f,.42f));
            else if(b.model=="Obstacles/Warehouse")Warehouse(t);
            else if(b.model=="Obstacles/Crane")Crane(t);
            else if(b.model=="Obstacles/WindTurbine")Turbine(t);
            else if(b.model=="Obstacles/Pipeline")Rod(t,Vector3.back,Vector3.forward,.1f,orange);
            else if(b.collision?.type=="box") Box(t,Vector3.zero,Vector3.one,c);
            else if(b.collision?.type=="cylinder" && b.model!="Obstacles/Island"){
                Rod(t,Vector3.down,Vector3.up,1,c);
                for(int i=0;i<3;i++)Rod(t,Vector3.up*(.1f+i*.3f),Vector3.up*(.2f+i*.3f),1.01f,i==1?orange:ivory);
            }
            else Land(t,Vector3.zero,1,1,b.id=="reef"?.9f:.6f);
        } else if(b.kind=="UUV"){ Submersible(t); } else if(b.id=="buoy" || b.model=="Targets/Buoy") Beacon(t);
        else Vessel(t,b.kind=="target");
        return body;
    }
    void OnDestroy(){foreach(var mat in palette.Values) Destroy(mat);}
}
