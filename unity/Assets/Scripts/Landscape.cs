using UnityEngine;

public partial class Coast {
    void Land(Transform t,Vector3 center,float width,float length,float height){
        const int n=49;
        var v=new Vector3[n*n];
        var indices=new System.Collections.Generic.List<int>[] {new System.Collections.Generic.List<int>(),new System.Collections.Generic.List<int>(),new System.Collections.Generic.List<int>()};
        for(int j=0;j<n;j++)for(int i=0;i<n;i++){
            int k=j*n+i;
            float x=i/24f-1,z=j/24f-1;
            float f=Mathf.PerlinNoise(x*3+16+center.x,z*3+27);
            float g=Mathf.PerlinNoise(x*12+9,z*12+23);
            float y=1.02f-1.62f*(x*x+z*z)+.75f*(f-.5f)+.31f*(g-.5f);
            v[k]=new Vector3(x*width,y*height,z*length);
            if(i>0 && j>0){
                int band=y<.11f?0:(y<.33f||g<.24f?1:2);
                indices[band].AddRange(new[]{k-n-1,k-1,k,k-n-1,k,k-n});
            }
        }
        Color rock=new Color(.35f,.33f,.29f);
        var go=Box(t,center,Vector3.one,rock);
        go.name="Headland";
        Destroy(go.GetComponent<BoxCollider>());
        var mesh=new Mesh{vertices=v,subMeshCount=3};
        for(int i=0;i<3;i++)mesh.SetTriangles(indices[i],i);
        mesh.RecalculateNormals();
        go.GetComponent<MeshFilter>().sharedMesh=mesh;
        go.GetComponent<Renderer>().sharedMaterials=new[]{Paint(sand),Paint(rock),Paint(height<1?rock:pine)};
        go.AddComponent<MeshCollider>().sharedMesh=mesh;
        go.AddComponent<MarineMesh>().data=mesh;
    }
    void Pier(Transform t){
        Box(t,new Vector3(0,.058f,0),new Vector3(1.55f,.09f,.55f),new Color(.52f,.49f,.43f));
        for(int i=-3;i<=3;i++)for(int s=-1;s<=1;s+=2){
            var p=new Vector3(i*.23f,0,s*.237f);
            Rod(t,p-Vector3.up*.65f,p+Vector3.up*.14f,.052f,rubber);
            Rod(t,p+Vector3.up*.14f,p+Vector3.up*.158f,.057f,Color.yellow);
        }
        Rod(t,Vector3.up*.1f,Vector3.up*.48f,.088f,ivory);
        Rod(t,Vector3.up*.31f,Vector3.up*.39f,.09f,Color.red);
        Rod(t,Vector3.up*.48f,Vector3.up*.56f,.14f,navy);
        Rod(t,Vector3.up*.56f,Vector3.up*.62f,.09f,Color.yellow);
    }
    void Landscape(Transform root,bool port){
        for(int i=0;i<8;i++){
            float a=i*Mathf.PI/4;
            Land(root,new Vector3(288*Mathf.Sin(a),0,288*Mathf.Cos(a)),142,126,port?36+14*(i%3):18+6*i);
        }
        if(!port)return;
        Box(root,new Vector3(110,-1,15),new Vector3(70,5,210),new Color(.46f,.45f,.42f));
        for(int i=0;i<6;i++){
            float z=i*31-60;
            Box(root,new Vector3(114,6,z),new Vector3(32,9,24),ivory);
            Box(root,new Vector3(114,10.8f,z),new Vector3(33,.8f,25),navy);
            for(int j=0;j<4;j++)
                Box(root,new Vector3(97.9f,4,z-9+j*6),new Vector3(.3f,5,4),glass);
            for(int j=0;j<6;j++)
                Box(root,new Vector3(87+j%3*2.7f,2.85f+(j/3)*2.7f,z),new Vector3(2.5f,2.6f,12),new[]{orange,navy,glass}[(i+j+j/3)%3]);
            if(i%2!=0)continue;
            Color ochre=new Color(.94f,.49f,.065f);
            for(int side=-1;side<=1;side+=2){
                var foot=new Vector3(79,1.5f,z+side*3);
                Rod(root,foot,foot+Vector3.up*23,.72f,ochre);
                Rod(root,foot+Vector3.up*23,foot+new Vector3(-19,13,0),.22f,rubber);
                Rod(root,foot+Vector3.up*23,foot+new Vector3(12,13,0),.22f,rubber);
            }
            Box(root,new Vector3(74,14.5f,z),new Vector3(36,1,7),ochre);
            Box(root,new Vector3(70,12.7f,z),new Vector3(3,2.6f,3),glass);
            Rod(root,new Vector3(60,14,z),new Vector3(60,6,z),.12f,rubber);
            Box(root,new Vector3(60,6,z),new Vector3(2,.6f,6),ochre);
        }
    }
}
