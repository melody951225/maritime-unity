using System.IO;
using UnityEngine;

public static class Capture {
    public static void Save(Transform platform, string path) {
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        Physics.SyncTransforms();
        var go = new GameObject("Survey");
        var camera = go.AddComponent<Camera>();
        camera.enabled=false;
        go.transform.position=platform.position+Vector3.up*4+platform.forward*3;
        go.transform.rotation=Quaternion.LookRotation(platform.forward-Vector3.up*.14f);
        camera.clearFlags=CameraClearFlags.SolidColor;
        camera.backgroundColor=new Color(.55f,.8f,.96f);
        var last=RenderTexture.active;
        var rt=RenderTexture.GetTemporary(640,360,24);
        var image=new Texture2D(640,360,TextureFormat.RGB24,false);
        try {
            camera.targetTexture=rt;
            camera.aspect=640f/360;
            camera.Render();
            RenderTexture.active=rt;
            image.ReadPixels(new Rect(0,0,640,360),0,0);
            image.Apply();
            File.WriteAllBytes(path+".png",image.EncodeToPNG());
            using(var output=new BinaryWriter(File.Create(path+".f32"))){
                for(int y=89;y>=0;y--) for(int x=0;x<160;x++){
                    Ray r=camera.ViewportPointToRay(new Vector3((x+.5f)/160,(y+.5f)/90,0));
                    output.Write(Physics.Raycast(go.transform.position,r.direction,out RaycastHit hit,500)?hit.distance:0f);
                }
            }
        } finally {
            RenderTexture.active=last;
            camera.targetTexture=null;
            RenderTexture.ReleaseTemporary(rt);
            Object.Destroy(image);
            Object.Destroy(go);
        }
    }
}
