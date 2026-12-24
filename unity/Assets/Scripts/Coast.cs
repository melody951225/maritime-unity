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
    public void Load(string world) {
        if(region) { region.SetActive(false); Destroy(region); }
        region = new GameObject(world);
        region.transform.SetParent(transform);
        var root = region.transform;
        var prefab = Resources.Load<GameObject>("Worlds/"+world);
        if(prefab) { Instantiate(prefab,root); return; }
        bool port=world=="harbor";
        Landscape(root,port);
    }
    public GameObject Model(SeaView.Body b,Color c) {
        var body=new GameObject(b.id);
        body.transform.SetParent(transform);
        body.transform.localScale=Vector3.one*b.radius;
        var t=body.transform;
        if(b.kind=="UAV") {
            Part(t,"body",PrimitiveType.Sphere,Vector3.zero,new Vector3(.7f,.44f,1),c);
            for(int i=0;i<4;i++){
                var p=new Vector3(i%2==0?1:-1,0,i<2?1:-1)*.65f;
                Part(t,"arm",PrimitiveType.Cube,p/2,new Vector3(.1f,.1f,1),Color.gray).transform.localRotation=Quaternion.LookRotation(p);
                Part(t,"rotor",PrimitiveType.Cylinder,p,new Vector3(.82f,.04f,.82f),Color.black);
            }
        } else if(b.kind=="obstacle"){
            if(b.id=="dock") Pier(t);
            else Land(t,Vector3.zero,1,1,b.id=="reef"?.9f:.6f);
        } else if(b.kind=="UUV"){
            Part(t,"Pressure hull",PrimitiveType.Sphere,Vector3.zero,new Vector3(.54f,.54f,2.12f),Color.yellow);
            Box(t,new Vector3(0,0,-.8f),new Vector3(.98f,.04f,.32f),rubber);
            Box(t,new Vector3(0,0,-.8f),new Vector3(.04f,.87f,.32f),rubber);
            Rod(t,Vector3.back,Vector3.back*1.18f,.27f,navy);
        } else if(b.id=="buoy") Beacon(t);
        else Vessel(t,b.kind=="target");
        return body;
    }
    void OnDestroy(){foreach(var mat in palette.Values) Destroy(mat);}
}
