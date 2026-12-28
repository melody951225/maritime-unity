using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using UnityEngine;

public sealed partial class SeaView {
    class Frame {
        public Packet packet;
        public string raw;
    }
    const int Capacity=1800;
    readonly List<Frame> live=new List<Frame>();
    List<Frame> review;
    Packet latestLive;
    bool resetScene,playing;
    int cursor;
    double playbackTime;
    string notice="";
    string[] files=Array.Empty<string>();
    int fileIndex;
    static string Folder => Path.GetFullPath(Path.Combine(Application.dataPath,"../../.work"));
    public bool Reviewing => review!=null;
    void Receive(Packet msg,string raw){
        if(latestLive==null || msg.elapsed<latestLive.elapsed){
            live.Clear();
            if(!Reviewing) resetScene=true;
        }
        latestLive=msg;
        if(live.Count>=Capacity)live.RemoveAt(0);
        live.Add(new Frame{packet=msg,raw=raw});
        if(!Reviewing)Draw(msg);
    }
    void Seek(int i){
        cursor=Mathf.Clamp(i,0,review.Count-1);
        var p=review[cursor].packet;
        playbackTime=p.elapsed;
        Draw(p);
    }
    public void Review(string path=null){
        try{
            var frames=new List<Frame>();
            if(path==null)frames.AddRange(live);
            else {
                foreach(var line in File.ReadLines(path)){
                    if(string.IsNullOrWhiteSpace(line))continue;
                    var p=JsonUtility.FromJson<Packet>(line);
                    if(p==null||p.type!="state"||p.entities==null)throw new InvalidDataException("Invalid recording");
                    frames.Add(new Frame{packet=p,raw=line});
                    if(frames.Count>=6000)break;
                }
            }
            if(frames.Count==0){notice="No frames";return;}
            playing=false;
            review=frames;
            resetScene=true;
            Seek(0);
            notice="Replay / "+frames.Count+" frames";
        } catch(Exception e){notice=e.Message;}
    }
    public void ResumeLive(){
        review=null;
        playing=false;
        resetScene=true;
        if(latestLive!=null)Draw(latestLive);
        else state=null;
        notice="";
    }
    void Update(){
        if(!Reviewing||!playing)return;
        playbackTime+=Time.unscaledDeltaTime;
        int next=cursor;
        while(next+1<review.Count && review[next+1].packet.elapsed<=playbackTime)next++;
        if(next!=cursor)Draw(review[cursor=next].packet);
        if(cursor==review.Count-1)playing=false;
    }
    void FindFiles(){
        Directory.CreateDirectory(Folder);
        files=Directory.GetFiles(Folder,"*.jsonl")
            .Concat(Directory.GetDirectories(Folder,"batch-*").SelectMany(d=>Directory.GetFiles(d,"*.jsonl")))
            .OrderByDescending(File.GetLastWriteTimeUtc).ToArray();
        fileIndex=0;
    }
    public string ExportData(){
        var frames=review??live;
        if(frames.Count==0)return null;
        try{
            Directory.CreateDirectory(Folder);
            string stem=Path.Combine(Folder,"monitor-"+DateTime.Now.ToString("yyyyMMdd-HHmmss-fff"));
            File.WriteAllLines(stem+".jsonl",frames.Select(f=>f.raw));
            var seen=new HashSet<string>();
            using(var output=new StreamWriter(stem+".csv")){
                output.WriteLine("world,generation,vehicle,sensor,tick,sim_s,channel,unit,measurement,truth,error");
                foreach(var f in frames)foreach(var b in f.packet.entities)foreach(var s in b.samples??Array.Empty<Sample>()){
                    string key=$"{f.packet.world},{f.packet.generation},{b.id},{s.sensor},{s.tick}";
                    if(!seen.Add(key))continue;
                    foreach(var p in s.pairs??Array.Empty<Pair>())
                        output.WriteLine(FormattableString.Invariant($"{key},{s.tick/50.0:F2},{p.label},{p.unit},{p.measured:R},{p.truth:R},{p.measured-p.truth:R}"));
                }
            }
            FindFiles();
            notice="Saved .work/"+Path.GetFileName(stem)+"  CSV + JSONL";
            return stem;
        } catch(Exception e){notice=e.Message;return null;}
    }
    void Timeline(){
        float y=Height-64;
        Fill(new Rect(0,y,Width,64),ink);
        if(GUI.Button(new Rect(12,y+6,96,24),Reviewing?"RETURN LIVE":"REVIEW")) {
            if(Reviewing)ResumeLive(); else Review();
        }
        if(GUI.Button(new Rect(116,y+6,85,24),"EXPORT"))ExportData();
        if(GUI.Button(new Rect(209,y+6,74,24),"FILES"))FindFiles();
        if(files.Length>0){
            if(GUI.Button(new Rect(290,y+6,260,24),Path.GetFileName(files[fileIndex])))fileIndex=(fileIndex+1)%files.Length;
            if(GUI.Button(new Rect(556,y+6,62,24),"LOAD"))Review(files[fileIndex]);
        }
        GUI.Label(new Rect(630,y+7,Width-632,24),notice);
        if(!Reviewing){
            GUI.Label(new Rect(14,y+33,Width-24,23),$"LIVE    /    Buffer {live.Count} of {Capacity} frames     |     FILES lists recordings    ·    Click filename to cycle");
            return;
        }
        if(GUI.Button(new Rect(12,y+34,96,24),playing?"Pause":"Play")){
            if(!playing&&cursor==review.Count-1)Seek(0);
            playing=!playing;
        }
        int pos=Mathf.RoundToInt(GUI.HorizontalSlider(new Rect(123,y+40,Width-410,18),cursor,0,Math.Max(1,review.Count-1)));
        if(pos!=cursor){playing=false;Seek(pos);}
        GUI.Label(new Rect(Width-275,y+34,270,24),$"REPLAY    {cursor+1} / {review.Count}     Live controls locked");
    }
}
