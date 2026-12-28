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
        if(b.kind=="UAV"){ Drone(t); } else if(b.kind=="obstacle"){
            if(b.id=="dock") Pier(t);
            else Land(t,Vector3.zero,1,1,b.id=="reef"?.9f:.6f);
        } else if(b.kind=="UUV"){ Submersible(t); } else if(b.id=="buoy") Beacon(t);
        else Vessel(t,b.kind=="target");
        return body;
    }
    void OnDestroy(){foreach(var mat in palette.Values) Destroy(mat);}
}
