using System.IO;
using UnityEngine;

public static class Capture {
    public static void Align(Camera lens,Transform platform,SeaView.MountData mount){
        lens.transform.position=platform.TransformPoint(SeaView.Ned(mount?.offset ?? new float[]{3,0,-4}));
        var a=mount?.rpy_deg ?? new float[]{0,-8,0};
        lens.transform.rotation=platform.rotation*Quaternion.Euler(0,a[2],0)*Quaternion.Euler(-a[1],0,0)*Quaternion.Euler(0,0,-a[0]);
        lens.cullingMask=~(1<<2);
        lens.fieldOfView=mount?.fov ?? 60;
    }
    public static void Save(Transform platform, SeaView.MountData mount, string path) {
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        Physics.SyncTransforms();
        var go = new GameObject("Survey");
        var camera = go.AddComponent<Camera>();
        camera.enabled=false;
        Align(camera,platform,mount);
        camera.clearFlags=CameraClearFlags.Skybox;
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
                    output.Write(Physics.Raycast(go.transform.position,r.direction,out RaycastHit hit,500,1<<SeaView.ProxyLayer)?hit.distance:0f);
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
