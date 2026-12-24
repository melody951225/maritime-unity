using UnityEngine;
using System.Collections.Generic;

public class Coast : MonoBehaviour {
    readonly Dictionary<Color, Material> palette = new Dictionary<Color, Material>();
    readonly Color sand = new Color(.79f,.68f,.48f), pine = new Color(.18f,.42f,.34f);
    GameObject region;
    public GameObject Part(Transform parent,string label,PrimitiveType type, Vector3 p, Vector3 size,Color color) {
        GameObject go = GameObject.CreatePrimitive(type);
        go.name = label;
        go.transform.SetParent(parent,false);
        go.transform.localPosition = p;
        go.transform.localScale = size;
        if (!palette.TryGetValue(color,out Material mat)) {
            mat = new Material(Shader.Find(color.a<1 ? "Sprites/Default" : "Standard"));
            mat.color = color;
            palette.Add(color,mat);
        }
        go.GetComponent<Renderer>().sharedMaterial = mat;
        return go;
    }
    public void Load(string world) {
        if(region) { region.SetActive(false); Destroy(region); }
        region = new GameObject(world);
        region.transform.SetParent(transform);
        var root = region.transform;
        Part(root,"Sea",PrimitiveType.Plane,Vector3.zero,Vector3.one*100,new Color(.03f,.58f,.71f,.56f));
        for(int i=0;i<100;i++) {
            float x=Mathf.Sin(i*47)*154, z=Mathf.Cos(i*71)*124;
            Part(root,"Ripple",PrimitiveType.Cube,new Vector3(x,.04f,z),new Vector3(1+i%6,.03f,.16f),new Color(.55f,.89f,.9f,.48f));
        }
        var prefab = Resources.Load<GameObject>("Worlds/"+world);
        if(prefab) { Instantiate(prefab,root); return; }
        bool port=world=="harbor";
        for(int i=0;i<9;i++) {
            var p=port ? new Vector3(112+Mathf.Sin(i)*8,-5,23*i-90) :
                new Vector3(i*21-90,-9,119+Mathf.Cos(i)*12);
            Part(root,"Beach",PrimitiveType.Sphere,p,new Vector3(64,20,49),sand);
            Part(root,"Headland",PrimitiveType.Sphere,p+Vector3.up*2,new Vector3(54,24+i%3*5,44),pine);
            if(port && i%2==0) {
                Part(root,"Pier",PrimitiveType.Cube,new Vector3(77,0,p.z),new Vector3(35,2,8),Color.gray);
                Part(root,"Store",PrimitiveType.Cube,new Vector3(74,4,p.z),new Vector3(11,6,7),i%4==0?Color.white:Color.red);
            }
        }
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
        } else if(b.kind=="obstacle") Part(t,"rock",PrimitiveType.Sphere,Vector3.zero,2*Vector3.one,c);
        else {
            Part(t,"hull",PrimitiveType.Sphere,Vector3.zero,new Vector3(1,.73f,2.5f),c);
            Part(t,"bridge",PrimitiveType.Cube,new Vector3(0,.39f,-.16f),new Vector3(.63f,.48f,.66f),Color.white);
            Part(t,"bow",PrimitiveType.Sphere,Vector3.forward*.88f,new Vector3(.45f,.5f,.56f),Color.black);
        }
        return body;
    }
    void OnDestroy(){foreach(var mat in palette.Values) Destroy(mat);}
}
