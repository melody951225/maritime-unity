using System;
using System.Collections.Generic;
using UnityEngine;

public sealed partial class SeaView {
    Texture2D waterfall;
    Sample lastPing;
    int lastGeneration;
    string lastWorld,lastSource;
    bool lastReview;
    readonly Color32[] pixels=new Color32[256*100];

    IEnumerable<Sample> Recent(Sample sample){
        var frames=review??live;
        int tick=sample.tick+1;
        for(int i=Reviewing?cursor:frames.Count-1;i>=0;i--){
            var p=frames[i].packet;
            if(p.world!=state.world||p.generation!=state.generation)yield break;
            var b=Array.Find(p.entities,v=>v.id==selected);
            if(b?.samples==null)yield break;
            var row=Array.Find(b.samples,v=>v.sensor==sample.sensor);
            if(row==null)yield break;
            if(row.tick>=tick)continue;
            tick=row.tick;
            yield return row;
        }
    }

    void Waterfall(Rect r,Sample s){
        if(!waterfall)waterfall=new Texture2D(256,100,TextureFormat.RGBA32,false){wrapMode=TextureWrapMode.Clamp};
        if(Event.current.type==EventType.Repaint && (lastPing==null||lastPing.tick!=s.tick||lastSource!=selected||lastGeneration!=state.generation||lastReview!=Reviewing||lastWorld!=state.world)){
            Array.Clear(pixels,0,pixels.Length);
            foreach(var ping in Recent(s)){
                int y=99-(s.tick-ping.tick)/10;
                if(y<0)break;
                if(ping.image_row?.Length!=256)continue;
                for(int i=0;i<256;i++){
                    int value=ping.image_row[i];
                    pixels[y*256+i]=new Color32((byte)value,(byte)(value*value/290),(byte)(value/4),255);
                }
            }
            waterfall.SetPixels32(pixels);
            waterfall.Apply(false);
            lastPing=s;
            lastGeneration=state.generation;
            lastWorld=state.world;
            lastSource=selected;
            lastReview=Reviewing;
        }
        Fill(r,Color.black);
        GUI.Label(r,$"  PORT   {s.range_max:F0} m       |       {s.range_max:F0} m   STBD     {s.sound_speed_m_s:F0} m/s");
        r.yMin+=24;
        GUI.DrawTexture(r,waterfall);
        Fill(new Rect(r.center.x,r.y,1,r.height),grid);
    }
}
