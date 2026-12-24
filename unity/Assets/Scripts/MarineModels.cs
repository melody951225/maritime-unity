using UnityEngine;

public partial class Coast {
    static readonly Color ivory=new Color(.96f,.96f,.9f), navy=new Color(.045f,.12f,.19f),
        orange=new Color(.99f,.27f,.04f), glass=new Color(.06f,.23f,.31f), rubber=new Color(.07f,.08f,.09f);
    GameObject Box(Transform t,Vector3 p,Vector3 size,Color c){
        return Part(t,"Panel",PrimitiveType.Cube,p,size,c);
    }
    void Rod(Transform t,Vector3 a,Vector3 b,float width,Color c){
        var d=b-a;
        Part(t,"Strut",PrimitiveType.Cylinder,(a+b)/2,new Vector3(width,d.magnitude/2,width),c)
            .transform.localRotation=Quaternion.FromToRotation(Vector3.up,d);
    }
    void Hull(Transform t,float bottom,float top,float lower,float upper,Color color){
        // Stations run aft to forward. Each band has its own plating and deck.
        float[] z={-1,-.8f,-.3f,.35f,.63f,.83f,.95f,1};
        float[] half={.21f,.234f,.25f,.246f,.205f,.132f,.064f,.004f};
        int n=z.Length;
        var v=new Vector3[n*4];
        var tris=new System.Collections.Generic.List<int>();
        void Quad(int a,int b,int c,int d){tris.AddRange(new[]{a,b,c,a,c,d});}
        for(int i=0;i<n;i++){
            int k=i*4;
            float w=half[i],rise=Mathf.Max(0,z[i]-.5f)*.08f;
            v[k]=new Vector3(-w*lower,bottom,z[i]*.97f);
            v[k+1]=new Vector3(w*lower,bottom,z[i]*.97f);
            v[k+2]=new Vector3(w*upper,top+rise,z[i]);
            v[k+3]=new Vector3(-w*upper,top+rise,z[i]);
            if(i>0)for(int j=0;j<4;j++){
                int a=k+j,b=k+(j+1)%4;
                Quad(a-4,b-4,b,a);
            }
        }
        Quad(3,2,1,0);
        Quad(v.Length-4,v.Length-3,v.Length-2,v.Length-1);
        var mesh=new Mesh{vertices=v,triangles=tris.ToArray()};
        mesh.RecalculateNormals();
        var go=Box(t,Vector3.zero,Vector3.one,color);
        go.name="Hull";
        Destroy(go.GetComponent<BoxCollider>());
        go.GetComponent<MeshFilter>().sharedMesh=mesh;
        go.AddComponent<MeshCollider>().sharedMesh=mesh;
        go.AddComponent<MarineMesh>().data=mesh;
    }
    void Vessel(Transform t,bool ferry){
        Hull(t,-.17f,.035f,.55f,.94f,new Color(.66f,.12f,.065f));
        Hull(t,.023f,.19f,.94f,1, ferry?navy:orange);
        Hull(t,.175f,.198f,1,1.02f,ivory);
        Box(t,new Vector3(0,.213f,-.14f),new Vector3(.45f,.026f,1.35f),rubber);
        float h=ferry?.4f:.24f;
        if(ferry){
            Box(t,new Vector3(0,.30f,-.11f),new Vector3(.4f,.18f,1.28f),ivory);
            Box(t,new Vector3(0,.395f,-.11f),new Vector3(.45f,.035f,1.34f),orange);
            for(int i=0;i<11;i++)
                Box(t,new Vector3(0,.321f,-.65f+i*.106f),new Vector3(.409f,.078f,.081f),glass);
            for(int side=-1;side<=1;side+=2){
                Rod(t,new Vector3(side*.125f,.39f,-.4f),new Vector3(side*.125f,.62f,-.48f),.103f,orange);
                Rod(t,new Vector3(side*.125f,.61f,-.48f),new Vector3(side*.125f,.66f,-.495f),.109f,rubber);
            }
        }
        Box(t,new Vector3(0,h+.067f,.15f),new Vector3(.36f,.136f,.55f),ivory);
        Box(t,new Vector3(0,h+.106f,.15f),new Vector3(.371f,.077f,.562f),glass);
        Box(t,new Vector3(0,h+.16f,.15f),new Vector3(.397f,.031f,.61f),ivory);
        for(int i=-2;i<=2;i++)
            Box(t,new Vector3(.086f*i,h+.102f,.15f),new Vector3(.012f,.09f,.57f),ivory);
        for(int i=0;i<4;i++)
            Box(t,new Vector3(0,h+.10f,-.107f+i*.168f),new Vector3(.378f,.085f,.011f),ivory);
        Rod(t,new Vector3(0,h+.16f,.06f),new Vector3(0,h+.49f,.06f),.023f,ivory);
        Box(t,new Vector3(0,h+.365f,.06f),new Vector3(.22f,.025f,.044f),navy);
        Part(t,"Radome",PrimitiveType.Sphere,new Vector3(0,h+.253f,.22f),Vector3.one*.135f,ivory);
        for(int s=-1;s<=1;s+=2){
            Box(t,new Vector3(s*.192f,h+.179f,.23f),Vector3.one*.034f,s<0?Color.red:Color.green);
            float x=s*.222f;
            for(int j=0;j<=10;j++){
                float z=-.9f+j*.145f;
                Rod(t,new Vector3(x,.198f,z),new Vector3(x,.29f,z),.009f,ivory);
            }
            Rod(t,new Vector3(x,.29f,-.9f),new Vector3(x,.29f,.55f),.011f,ivory);
            Rod(t,new Vector3(x,.29f,.55f),new Vector3(0,.29f,.94f),.011f,ivory);
            for(int i=0;i<5;i++)
                Rod(t,new Vector3(.246f*s,.06f,-.67f+i*.28f),new Vector3(.246f*s,.19f,-.67f+i*.28f),.034f,rubber);
        }
    }
    void Beacon(Transform t){
        Rod(t,Vector3.down*.32f,Vector3.up*.24f,1.06f,orange);
        Rod(t,Vector3.up*.14f,Vector3.up*.19f,1.09f,rubber);
        Rod(t,Vector3.up*.24f,Vector3.up*.73f,.51f,ivory);
        Rod(t,Vector3.up*.46f,Vector3.up*.63f,.53f,orange);
        for(int i=0;i<4;i++){
            var p=Quaternion.Euler(0,i*90,0)*Vector3.forward;
            Rod(t,p*.33f+Vector3.up*.26f,p*.16f+Vector3.up*1.35f,.04f,orange);
            Rod(t,p*.33f+Vector3.up*.26f,-p*.16f+Vector3.up*1.35f,.024f,orange);
        }
        Rod(t,Vector3.up*1.35f,Vector3.up*1.42f,.48f,orange);
        Rod(t,Vector3.up*1.42f,Vector3.up*1.6f,.17f,Color.yellow);
    }
}
class MarineMesh : MonoBehaviour {
    public Mesh data;
    void OnDestroy(){Destroy(data);}
}
