// Проверка серверного скрипта теста «Санга» (Code.gs) на имитации Google: node tools/regress/sanga/gs_flow.js <путь к Code.gs>
const fs=require('fs');
// --- имитация сервисов Google ---
const sheets={},mails=[],props={PAGE_URL:'https://x/sanga/'},cache={};let now=Date.parse('2026-12-14T10:00:00Z');
const RealDate=Date;global.Date=class extends RealDate{constructor(...a){super(...(a.length?a:[now]))}static now(){return now}};
function mkSheet(name){const rows=[];const sh={rows,appendRow:r=>rows.push(r.slice()),getLastRow:()=>rows.length,setFrozenRows(){},
 getDataRange:()=>({getValues:()=>rows.map(r=>r.slice())}),getRange:(r,c)=>({setValue:v=>{while(rows[r-1].length<c)rows[r-1].push('');rows[r-1][c-1]=v},getValue:()=>rows[r-1][c-1]})};return sh}
global.SpreadsheetApp={getActiveSpreadsheet:()=>({getSheetByName:n=>sheets[n],insertSheet:n=>(sheets[n]=mkSheet(n))})};
global.PropertiesService={getScriptProperties:()=>({getProperty:k=>props[k]})};
global.LockService={getScriptLock:()=>({waitLock(){},releaseLock(){}})};
global.CacheService={getScriptCache:()=>({get:k=>cache[k]||null,put:(k,v)=>{cache[k]=v}})};
global.MailApp={sendEmail:o=>mails.push(o)};
global.Utilities={computeDigest:(a,s)=>Array.from(require('crypto').createHash('sha256').update(String(s)).digest()).map(x=>x>127?x-256:x),
 DigestAlgorithm:{SHA_256:1},getUuid:()=>require('crypto').randomUUID(),base64Encode:s=>Buffer.from(String(s)).toString('base64'),formatDate:d=>d.toISOString().slice(0,10)};
global.ContentService={createTextOutput:t=>({setMimeType(){return this},t}),MimeType:{JSON:1}};
global.ScriptApp={getProjectTriggers:()=>[],newTrigger:()=>({timeBased:()=>({everyDays:()=>({atHour:()=>({create(){}})})})})};
eval(fs.readFileSync(process.argv[2],'utf8'));
const call=d=>JSON.parse(doPost({postData:{contents:JSON.stringify(d)}}).t);
let ok=0,bad=0;const T=(c,m)=>{c?ok++:(bad++,console.log('BUG',m))};
setup();
// создание
const c=call({action:'create',leader:'Лидер',team:'Кухня',email:'L@ex.ru',size:6});
T(c.team&&c.key&&c.deadline,'создание');T(mails.length===1&&mails[0].body.includes('#t='+c.team)&&mails[0].body.includes('#r='+c.key),'письмо со ссылками');
T(call({action:'create',leader:'',team:'К',email:'a@b.ru',size:5}).error==='bad','пустое имя отклонено');
T(call({action:'team',team:c.team}).team==='Кухня','команда по ссылке');
T(call({action:'team',team:'zzzzzzzzzz'}).error==='notfound','неизвестная ссылка');
T(call({action:'leader',key:c.team}).error==='notfound','код команды не открывает страницу лидера');
// ответы
const ans=[1,1,1,1,1,1,1,1,1,1,4,1,4,4];
for(let i=0;i<3;i++)T(call({action:'submit',team:c.team,answers:ans}).ok,'ответ '+i);
T(call({action:'submit',team:c.team,answers:[9,9]}).error==='bad','кривые ответы отклонены');
T(call({action:'submit',team:c.team,answers:ans.map((x,i)=>i===0?7:x)}).error==='bad','вариант вне диапазона отклонён');
let L=call({action:'leader',key:c.key});T(L.n===3&&!L.closed&&L.stats===null,'пока открыт — без статистики');
T(call({action:'close',key:c.key}).error==='few','<4 — закрыть нельзя');
call({action:'submit',team:c.team,answers:[2,2,2,2,2,2,2,2,2,2,2,2,2,2]});
T(call({action:'predict',key:c.key,answers:[3,3,3,3,3,3,3,3,3,3,3,3,3,3]}).ok,'тест лидера сохранён');
L=call({action:'leader',key:c.key});T(L.n===4&&L.stats===null&&L.pred&&L.pred.length===14,'4 ответа, открыт — всё ещё без статистики');
T(call({action:'close',key:c.key}).ok,'закрытие');
L=call({action:'leader',key:c.key});T(L.closed&&L.stats&&L.stats.n===4,'после закрытия — статистика');
T(L.stats.qs.every(q=>!('dist' in q))&&L.stats.qs[9].low&&!('low' in L.stats.qs[0]),'в статистике нет счётчиков по вариантам, чувствительные — только корзины');
T(!JSON.stringify(L).includes('"rows"'),'сырые ответы не отдаются');
T(call({action:'submit',team:c.team,answers:ans}).error==='closed','после закрытия ответить нельзя');
// продление и срок
const c2=call({action:'create',leader:'Л2',team:'Школа',email:'s@ex.ru',size:5});
call({action:'submit',team:c2.team,answers:ans});
now+=8*864e5;
T(call({action:'team',team:c2.team}).closed,'через 8 дней тест закрыт по сроку');
T(call({action:'leader',key:c2.key}).stats===null,'по сроку, но <4 — без статистики');
const m0=mails.length;dailyCheck();T(mails.length===m0+1&&mails.at(-1).body.includes('продлить'),'письмо о завершении (<4): предложение продлить');
dailyCheck();T(mails.length===m0+1,'письмо не повторяется');
T(mails.filter(m=>m.to==='L@ex.ru').length===1,'команде, закрытой вручную, письмо по сроку не уходит');
T(call({action:'extend',key:c2.key}).ok&&!call({action:'team',team:c2.team}).closed,'продление открывает тест');
for(let i=0;i<4;i++)call({action:'submit',team:c2.team,answers:ans});
now+=8*864e5;dailyCheck();T(mails.at(-1).body.includes('Статистика на вашей странице'),'письмо о готовых результатах после продления');
// повторная отправка ссылок
const m1=mails.length;T(call({action:'resend',email:'nobody@ex.ru'}).ok&&mails.length===m1,'чужой адрес: ответ тот же, письма нет');
call({action:'resend',email:'l@EX.ru'});T(mails.length===m1+1&&mails.at(-1).body.includes('#r='+c.key),'ссылка лидеру по почте (регистр не важен)');
call({action:'resend',email:'l@ex.ru'});call({action:'resend',email:'l@ex.ru'});const m2=mails.length;call({action:'resend',email:'l@ex.ru'});
T(mails.length===m2,'не больше 3 писем в сутки на адрес');
// лимит создания
let lim=0;for(let i=0;i<6;i++){if(call({action:'create',leader:'Л',team:'К'+i,email:'spam@ex.ru',size:5}).error==='limit')lim++}
T(lim===1,'не больше 5 тестов в сутки на адрес (6-й отклонён)');
T(call({action:'nope'}).error==='unknown','неизвестное действие');
console.log('OK',ok,'BUG',bad);
