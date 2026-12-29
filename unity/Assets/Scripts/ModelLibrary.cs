using UnityEngine;
using System;

public sealed partial class SeaView {
    int cameraIndex;
    MountData ActiveCamera(){
        var mounts=Array.Find(state.entities,b=>b.id==selected)?.cameras;
        return mounts?.Length>0 ? mounts[cameraIndex%mounts.Length] : null;
    }
    public static Vector3 Ned(float[] v)=>new Vector3(v[1],-v[2],v[0]);

    public static void VisualOnly(GameObject go){
        foreach(var c in go.GetComponentsInChildren<Collider>(true))c.enabled=false;
        foreach(var r in go.GetComponentsInChildren<Rigidbody>(true))r.isKinematic=true;
    }

    GameObject BuildBody(Body b){
        var root=new GameObject(b.id);
        root.transform.SetParent(transform,false);
        BuildProxy(b,root.transform);
        if(b.embedded && coast.imported)return root;
        var c=b.collision;
        var asset=Resources.Load<GameObject>("Models/"+(b.model??b.kind));
        if(!asset && SurveyModels.Build(b.model,root.transform))return root;
        if(!asset && b.model!=b.kind)asset=Resources.Load<GameObject>("Models/"+b.kind);
        GameObject visual;
        if(asset)visual=Instantiate(asset,root.transform,false);
        else {
            visual=coast.Model(b,Color.gray);
            visual.transform.SetParent(root.transform,false);
            if(c!=null && !string.IsNullOrEmpty(c.type) && (c.type!="sphere" || b.kind=="obstacle")){
                var renderers=visual.GetComponentsInChildren<Renderer>();
                Bounds bounds=renderers[0].bounds;
                foreach(var r in renderers)bounds.Encapsulate(r.bounds);
                var size=c.type=="box"?new Vector3(c.width,c.height,c.length):
                    new Vector3(2*c.radius,c.type=="sphere"?2*c.radius:c.height,2*c.radius);
                Vector3 scale=new Vector3(size.x/bounds.size.x,size.y/bounds.size.y,size.z/bounds.size.z);
                visual.transform.localScale=Vector3.Scale(visual.transform.localScale,scale);
                visual.transform.localPosition=Ned(c.offset)-Vector3.Scale(bounds.center,scale);
            }
        }
        VisualOnly(visual);
        return root;
    }
    void BuildProxy(Body b,Transform parent){
        var c=b.collision;
        if(c==null||string.IsNullOrEmpty(c.type))return;
        var yaw=new GameObject("Heading / "+b.id).transform;
        yaw.SetParent(parent,false);
        proxies[b.id]=yaw;
        var proxy=new GameObject("Proxy / "+b.id);
        proxy.layer=ProxyLayer;
        proxy.transform.SetParent(yaw,false);
        proxy.transform.localPosition=Ned(c.offset);
        if(c.type=="box")proxy.AddComponent<BoxCollider>().size=new Vector3(c.width,c.height,c.length);
        else if(c.type=="sphere")proxy.AddComponent<SphereCollider>().radius=c.radius;
        else {
            var temp=GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            temp.SetActive(false);
            proxy.AddComponent<MeshCollider>().sharedMesh=temp.GetComponent<MeshFilter>().sharedMesh;
            proxy.transform.localScale=new Vector3(2*c.radius,c.height/2,2*c.radius);
            Destroy(temp);
        }
    }
}
