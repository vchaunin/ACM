// Сверка подсчёта страницы и Code.gs: node tools/regress/sanga/parity.js staging/practicum/sanga/index.html <путь к Code.gs>
// Сверка подсчёта: страница vs Code.gs на 3000 случайных командах
const fs=require('fs');const s=fs.readFileSync(process.argv[2],'utf8');
const js=s.slice(s.lastIndexOf('<script>')+8,s.lastIndexOf('</script>'));
const pick=(a,b)=>js.slice(js.indexOf(a),js.indexOf(b));
const page={};(new Function('out',pick('const SHARE=','// ===== Хранилище')+';out.agg=aggregate;out.pp=personPcts;out.Q=Q'))(page);
const gs={};(new Function('out',fs.readFileSync(process.argv[3],'utf8')+';out.agg=aggregate;out.pp=personPcts'))(gs);
let bad=0;
for(let t=0;t<3000;t++){
 const n=4+Math.floor(Math.random()*8);
 const rows=Array.from({length:n},()=>page.Q.map(q=>Math.floor(Math.random()*q.o.length)));
 const a=page.agg(rows),b=gs.agg(rows);
 if(JSON.stringify(a)!==JSON.stringify(b)){bad++;if(bad<3)console.log('DIFF',JSON.stringify(a).slice(0,200),'\n',JSON.stringify(b).slice(0,200))}
 const r=rows[0];if(JSON.stringify(page.pp(r))!==JSON.stringify(gs.pp(r)))bad++;
}
console.log(bad?'РАСХОЖДЕНИЙ: '+bad:'подсчёт совпадает на 3000 командах');
