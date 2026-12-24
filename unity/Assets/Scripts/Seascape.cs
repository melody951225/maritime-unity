using UnityEngine;

public class Seascape : MonoBehaviour {
    Material surface,sky;
    Mesh mesh;
    public void Init(){
        sky=new Material(Resources.Load<Shader>("Marine/Horizon"));
        RenderSettings.skybox=sky;
        RenderSettings.fog=true;
        RenderSettings.fogMode=FogMode.ExponentialSquared;
        RenderSettings.fogDensity=.0035f;
        RenderSettings.fogColor=new Color(.77f,.85f,.91f);
        RenderSettings.ambientMode=UnityEngine.Rendering.AmbientMode.Trilight;
        RenderSettings.ambientSkyColor=new Color(.72f,.8f,.91f);
        RenderSettings.ambientEquatorColor=new Color(.50f,.57f,.66f);
        RenderSettings.ambientGroundColor=new Color(.28f,.34f,.40f);
        surface=new Material(Resources.Load<Shader>("Marine/Swell"));
        mesh=Grid();
        var go=new GameObject("Ocean",typeof(MeshFilter),typeof(MeshRenderer),typeof(BoxCollider));
        go.transform.SetParent(transform);
        go.GetComponent<MeshFilter>().sharedMesh=mesh;
        var renderer=go.GetComponent<MeshRenderer>();
        renderer.sharedMaterial=surface;
        renderer.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
        go.GetComponent<BoxCollider>().size=new Vector3(1800,.002f,1800);
    }
    public void UpdateSea(float time,bool harbor){
        surface.SetFloat("_Clock",time);
        surface.SetFloat("_Chop",harbor?.68f:1.25f);
    }
    static Mesh Grid(){
        const int n=401;
        var v=new Vector3[n*n];
        var t=new int[6*(n-1)*(n-1)];
        int j=0;
        float Axis(int a){
            float x=(a-200)/200f;
            return x*160+740*x*Mathf.Pow(x*x,4);
        }
        for(int z=0;z<n;z++)for(int x=0;x<n;x++){
            int k=z*n+x;
            v[k]=new Vector3(Axis(x),0,Axis(z));
            if(x==0||z==0)continue;
            t[j++]=k-n-1;t[j++]=k-1;t[j++]=k;
            t[j++]=k-n-1;t[j++]=k;t[j++]=k-n;
        }
        return new Mesh{indexFormat=UnityEngine.Rendering.IndexFormat.UInt32,vertices=v,triangles=t};
    }
    void OnDestroy(){Destroy(surface);Destroy(sky);Destroy(mesh);}
}
