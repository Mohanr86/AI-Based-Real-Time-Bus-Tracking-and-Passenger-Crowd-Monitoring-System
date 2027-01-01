"use strict";
const statusBox=document.getElementById("status");
const map=L.map("map").setView([13.08,80.27],11);
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{attribution:"© OpenStreetMap contributors",maxZoom:19}).addTo(map);
let marker,last=0,details="",follow=true;
map.on("dragstart",()=>follow=false);
function refresh(){
  if(!last)return;
  const age=Math.floor((Date.now()-last)/1000);
  if(age>45){
    statusBox.textContent="Signal lost or trip ended. Waiting for fresh GPS.";
    if(marker){marker.remove();marker=null;}
  }else statusBox.textContent=details+" · Updated "+Math.max(0,age)+" s ago";
}
// Android Signature emits DER. Web Crypto verifies the fixed-width P-256 pair.
function signature(bytes){
  if(bytes[0]!==48 || bytes[1]!==bytes.length-2)throw Error();
  const raw=new Uint8Array(64);
  let offset=2;
  for(let end of [32,64]){
    if(bytes[offset++]!==2)throw Error();
    const n=bytes[offset++];
    if(n<1 || n>33 || bytes[offset]>127 || offset+n>bytes.length)throw Error();
    if(n===33 && bytes[offset]!==0)throw Error();
    raw.set(bytes.slice(offset+Math.max(0,n-32),offset+n),end-Math.min(32,n));
    offset+=n;
  }
  if(offset!==bytes.length)throw Error();
  return raw;
}
async function receive(bytes,key){
  const length=bytes[0]===4?45:bytes[0]===2?33:0;
  if(!length || bytes.length>length+72)return;
  const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
  const time=Number(view.getBigInt64(1)),lat=view.getFloat64(9),lon=view.getFloat64(17);
  if(time<=last || Date.now()-time>45000 || time>Date.now()+10000 || !(Math.abs(lat)<=90 && Math.abs(lon)<=180))return;
  if(!await crypto.subtle.verify({name:"ECDSA",hash:"SHA-256"},key,signature(bytes.subarray(length)),bytes.subarray(0,length)) || time<=last)return;
  last=time;
  if(!marker){
    marker=L.marker([lat,lon],{icon:L.divIcon({className:"pin",html:"BUS",iconSize:[52,28]})}).addTo(map);
    map.setView([lat,lon],16);
  }else{
    marker.setLatLng([lat,lon]);
    if(follow)map.panTo([lat,lon]);
  }
  const blocked=length===45 && view.getBigInt64(37)>BigInt(Date.now());
  details=(blocked?"Route obstruction reported · ":"")+"Last GPS "+new Date(time).toLocaleTimeString();
  refresh();
}
async function connect(){
  const params=new URLSearchParams(location.hash.slice(1));
  if(!params.has("key"))return;
  const spki=Uint8Array.from(atob(params.get("key")),c=>c.charCodeAt(0));
  const key=await crypto.subtle.importKey("spki",spki,{name:"ECDSA",namedCurve:"P-256"},false,["verify"]);
  const id=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",spki)),n=>n.toString(16).padStart(2,"0")).join("");
  const topic="smartbus/chennai/v4/gps/"+id;
  document.getElementById("name").textContent="Bus "+(params.get("bus")||"").slice(0,16)+" · "+id.slice(-6).toUpperCase();
  statusBox.textContent="Connecting…";
  const client=mqtt.connect("wss://broker.emqx.io:8084/mqtt",{reconnectPeriod:4000,clean:true});
  client.on("connect",()=>client.subscribe(topic,()=>{if(!last)statusBox.textContent="Waiting for live GPS. The driver must be sharing."; }));
  client.on("offline",()=>{if(!last)statusBox.textContent="Relay offline · retrying";});
  client.on("message",(name,packet)=>{if(name===topic)receive(packet,key).catch(()=>{});});
  setInterval(refresh,1000);
}
connect().catch(()=>{statusBox.textContent="Cannot open this trip. Check the link and your connection.";});
