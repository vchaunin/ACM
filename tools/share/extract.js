// Достаёт из страницы теста таблицу типов MX, картинки и тексты «природы» для страниц-превью
const fs=require('fs');const VIS_URL='';const [,,quiz]=process.argv;
const s=fs.readFileSync(`staging/quizzes/${quiz}/index.html`,'utf8');
const grab=(re)=>{const m=s.match(re);return m?eval('('+m[1]+')'):null};
const MX=grab(/const MX=(\{[\s\S]*?\n\});/);
const IMG=grab(/const IMG=(\{[\s\S]*?\});\n/);
const natHead=grab(/const natHead=(\{[^}]*\})\[nk\]/);
const natImg=grab(/const img=(\{[^;]*?\})\[nk\];/);
const natTxt=grab(/\$\('lvlText'\)\.(?:textContent|innerHTML)=(\{[\s\S]*?\})\[nk\];/);
const title=s.match(/<title>([^<·]*)/)[1].trim();
const len=s.match(/<span class="meta"><span>([^<]*)<\/span><span>([^<]*)<\/span>/);
console.log(JSON.stringify({title,len:len[1]+', '+len[2],MX,IMG,natHead,natImg,natTxt}));
