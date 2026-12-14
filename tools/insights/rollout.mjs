// Internal local-only reader for the rollout segments selected by Codex.
// zlib is built into Node 22.15+. The only output channel is the parent process.
import fs from 'node:fs';
import readline from 'node:readline';
import {createZstdDecompress} from 'node:zlib';
import {once} from 'node:events';
import {pipeline} from 'node:stream/promises';

const names = new Set(['UserMessage','AgentMessage','CommandExecution','FileChange','McpToolCall','WebSearch','ImageView','ImageGeneration']);
const send = async data => {
  if (!process.stdout.write(JSON.stringify(data) + '\n')) await once(process.stdout, 'drain');
};

function item(v) {
  const {type,id,status} = v;
  let o = {type:type[0].toLowerCase()+type.slice(1),id,status};
  if (type === 'UserMessage' || type === 'AgentMessage') {
    const text = (v.content || []).map(a=>a.text || '').join('\n');
    if(type==='UserMessage') o.content=[{type:'text',text}];
    else Object.assign(o,{text,phase:v.phase});
  }
  if(type==='CommandExecution') Object.assign(o,{command:v.command,exitCode:v.exit_code});
  if(type==='McpToolCall') Object.assign(o,{server:v.server,tool:v.tool});
  return o;
}

async function read(filename) {
  const source=fs.createReadStream(filename);
  const stream=filename.endsWith('.zst')?createZstdDecompress():source;
  const done = stream===source ? null : pipeline(source,stream).catch(err=>{stream.destroy(err);return err;});
  let ordinal=0, offset=0, bad=0, records=0;
  const turns = new Map();
  try {
    for await (const line of readline.createInterface({input:stream,crlfDelay:Infinity})) {
      const pos=offset;
      offset+=Buffer.byteLength(line,'utf8')+1;
      const idx=ordinal++;
      // Only agent-visible canonical events. Drop reasoning, tool output and raw response duplicates.
      if(!line.includes('"event_msg"') && !line.includes('"session_meta"')) continue;
      let r;
      try {r=JSON.parse(line);} catch {bad++; continue;}
      const o = r.ordinal ?? idx, p=r.payload||{};
      if(r.type==='session_meta') {
        await send({kind:'meta',id:p.id,base:p.history_base,source:typeof p.source==='string'?p.source:'internal',fork:p.forked_from_id});
        continue;
      }
      if(r.type!=='event_msg') continue;
      let tid=p.turn_id;
      if(p.type==='thread_rolled_back') {await send({kind:'rollback',o,pos,n:p.num_turns});continue;}
      if(!tid) continue;
      if(p.type==='task_started'){
        turns.set(tid,true);
        await send({kind:'start',o,pos,tid,at:p.started_at ?? Math.floor(Date.parse(r.timestamp)/1000)});
      } else if(p.type==='item_completed' && names.has(p.item?.type)){
        records++;
        await send({kind:'item',o,pos,tid,value:item(p.item)});
      } else if(['task_complete','turn_aborted','turn_failed'].includes(p.type)){
        await send({kind:'end',o,pos,tid,status:p.type==='task_complete'?'completed':p.type==='turn_aborted'?'interrupted':'failed'});
      }
    }
    if(await done) throw new Error('zstd');
    await send({kind:'eof',bad,records,turns:turns.size});
  } finally {stream.destroy();source.destroy();}
}
for await (const input of readline.createInterface({input:process.stdin,crlfDelay:Infinity})) {
  try {await read(JSON.parse(input));}
  catch {await send({kind:'eof',failed:true});}
}
