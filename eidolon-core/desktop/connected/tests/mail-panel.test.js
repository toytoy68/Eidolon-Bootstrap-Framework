const test=require('node:test'),assert=require('node:assert/strict');
const {mount}=require('../src/mail-panel.js');
function fixture(){
 const nodes={};
 function node(){return {value:'',checked:false,hidden:false,textContent:'',disabled:false,events:{},children:[],addEventListener(k,f){this.events[k]=f;},appendChild(n){this.children.push(n);}};}
 const doc={getElementById(id){return nodes[id]||(nodes[id]=node());},createElement(){return node();},createTextNode(text){return {textContent:text};}};
 const calls=[];const conv={service:async(route,data)=>{calls.push({route,data:JSON.parse(JSON.stringify(data))});return {ok:true,json:route==='mail_status'?{accounts:[]}:{status:'CREDENTIALS_SAVED_CONNECTION_NOT_PROBED'}};}};
 for (const id of ["address","secret","client","provider","trash","invoices","moves","account"]) doc.getElementById("mail-"+id);
 const panel=mount(doc,conv);return {nodes,calls,panel};
}
test('credentials use dedicated route and are cleared from input, never dialogue',async()=>{
 const {nodes,calls,panel}=fixture();nodes['mail-provider'].value='free';nodes['mail-address'].value='test@example.invalid';nodes['mail-secret'].value='private-secret';
 await nodes['mail-form'].events.submit({preventDefault(){}});
 assert.equal(calls[0].route,'mail_configure');assert.equal(calls[0].data.secret,'private-secret');assert.equal(nodes['mail-secret'].value,'');
 assert.ok(!nodes['mail-output'].textContent.includes('private-secret'));panel.beforeClose();assert.equal(nodes['mail-address'].value,'');
});
test('closed conversation hides account panel and discards current secrets',()=>{
 const {nodes,panel}=fixture();nodes['mail-secret'].value='private';panel.update({phase:'closed'});assert.equal(nodes['mail-panel'].hidden,true);assert.equal(nodes['mail-secret'].value,'');
});
