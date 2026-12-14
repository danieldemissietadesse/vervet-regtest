const $=id=>document.getElementById(id)
async function run(){
 const response=await fetch('./run.json')
 if(!response.ok)throw Error()
 const {events}=await response.json()
 let timer=null
 const stop=()=>{clearInterval(timer);timer=null;$('play').textContent=+$('scrub').value===events.length-1?'Replay':'Play run'}
 function draw(index){
   const {nodes,note}=events[index], active=nodes.filter(n=>n.tip)
   $('height').textContent=active[0].height
   $('tip').textContent=active[0].tip
   $('online').textContent=active.length+' / '+nodes.length
   $('phase').textContent=['Connected','Mining','Mining','Mining','Site outage','Failover','Rejoined','Recovered'][index]
   $('consensus').textContent=new Set(active.map(n=>n.tip)).size===1?'All online nodes agree':'Waiting for sync'
   $('note').textContent=note;$('scrub').value=index
   $('count').textContent='0'+(index+1)+' / 08'
   $('bale-line').style.opacity=nodes[1].tip?1:.12
   $('machines').innerHTML=nodes.map(({site,height,generated},i)=>`<g transform="translate(${[360,136,584][i]} ${[112,235,235][i]})" color="${height===null?'#656963':'#eab989'}">
   <use href="#unit" y="0"/><use href="#unit" y="-22"/><use href="#unit" y="-44"/>
   <g text-anchor="middle" fill="currentColor"><text y="-39" font-size="18">${height===null?'OFF':height}</text><text y="89" font-size="21">${site}</text><text y="112" font-size="15" fill="#c3c5be">${generated} mined</text></g></g>`).join('')
   if(index===events.length-1)stop()
 }
 $('play').onclick=()=>{if(timer)return stop();if(+$('scrub').value===7)draw(0);$('play').textContent='Pause';timer=setInterval(()=>draw(+$('scrub').value+1),2400)}
 $('next').onclick=()=>{stop();draw((+$('scrub').value+1)%events.length);stop()}
 $('scrub').oninput=e=>{stop();draw(+e.target.value)}
 draw(0)
}
run().catch(()=>{$('note').textContent='Open this page via a local web server with run.json alongside it.'})
