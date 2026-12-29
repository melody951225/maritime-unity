using System.Collections.Generic;
using System.IO;
using UnityEngine;
using UnityEngine.Rendering;

public static class SurveyModels {
    static readonly Dictionary<string,string> keys=new Dictionary<string,string>{
        {"USV/WamV","WamV"},{"UUV/BlueROV2","BlueROV2"},{"UAV/X500","X500"},{"HelsinkiHarbor","HelsinkiHarbor"}
    };
    static readonly Dictionary<string,List<(Mesh,Material)>> cache=new Dictionary<string,List<(Mesh,Material)>>();
    public static bool Exists(string name)=>name!=null && keys.TryGetValue(name,out var key) && Resources.Load<TextAsset>("Survey/"+key);
    public static GameObject Build(string name,Transform parent){
        if(!Exists(name))return null;
        string key=keys[name];
        if(!cache.TryGetValue(key,out var parts)||!parts[0].Item1||!parts[0].Item2){
            parts=new List<(Mesh,Material)>();
            using(var br=new BinaryReader(new MemoryStream(Resources.Load<TextAsset>("Survey/"+key).bytes))){
                int count=br.ReadInt32();
                for(int i=0;i<count;i++){
                    int n=br.ReadInt32(),m=br.ReadInt32();
                    var material=new Material(Shader.Find("Standard"));
                    material.color=new Color(br.ReadSingle(),br.ReadSingle(),br.ReadSingle());
                    material.SetFloat("_Glossiness",.25f);
                    if(key=="WamV")material.mainTexture=Resources.Load<Texture2D>("Survey/WamVColor");
                    var v=new Vector3[n];
                    var uv=new Vector2[n];
                    var indices=new int[m*3];
                    for(int j=0;j<n;j++)v[j]=new Vector3(br.ReadSingle(),br.ReadSingle(),br.ReadSingle());
                    for(int j=0;j<n;j++)uv[j]=new Vector2(br.ReadSingle(),br.ReadSingle());
                    for(int j=0;j<indices.Length;j++)indices[j]=br.ReadInt32();
                    var mesh=new Mesh{name=key,indexFormat=IndexFormat.UInt32,vertices=v,uv=uv,triangles=indices};
                    mesh.RecalculateNormals();
                    mesh.RecalculateBounds();
                    parts.Add((mesh,material));
                }
            }
            cache[key]=parts;
        }
        var root=new GameObject(key);
        root.transform.SetParent(parent,false);
        foreach(var part in parts){
            var go=new GameObject("Surface");
            go.transform.SetParent(root.transform,false);
            go.AddComponent<MeshFilter>().sharedMesh=part.Item1;
            go.AddComponent<MeshRenderer>().sharedMaterial=part.Item2;
        }
        return root;
    }
}
