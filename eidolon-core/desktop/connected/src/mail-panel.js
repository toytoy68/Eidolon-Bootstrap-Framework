/* ==========================================================
 * Projet      : Eidolon Core
 * Organisation: Eidolon Core Technologies (ECT)
 * Fichier     : mail-panel.js
 * Description : Connexion privee aux messageries, hors dialogue et historique.
 * Standard    : Eidolon Presentation Standard v1
 * ========================================================== */
(function (root) {
  "use strict";
  function mount(doc, conv) {
    var panel=doc.getElementById("mail-panel"); if (!panel) return null;
    var session=null, busy=false, generation=0;
    function el(id) { return doc.getElementById("mail-"+id); }
    function clear() { generation++; session=null; el("secret").value=""; el("address").value=""; el("client").value=""; el("moves").checked=false; el("account").textContent=""; el("output").textContent=""; el("oauth").textContent=""; el("poll").hidden=true; }
    function provider() {
      var ms=el("provider").value==="hotmail";
      el("secret-row").hidden=ms; el("client-row").hidden=!ms;
      el("secret").value="";
      el("save").textContent=ms ? "Autoriser chez Microsoft" : "Enregistrer ce compte";
      el("help").textContent=ms ? "Hotmail : ID d’application Eidolon enregistré chez Microsoft, comptes personnels et flux client public activés. Active aussi IMAP dans Outlook.com." :
        el("provider").value==="gmail" ? "Gmail : mot de passe d’application Google (validation en deux étapes). Ton mot de passe Google habituel ne convient pas." : "Free : adresse email complète et mot de passe de cette messagerie.";
      el("trash").value=el("provider").value==="gmail" ? "[Gmail]/Trash" : "Trash";
      el("invoices").value="Factures";
    }
    async function call(route, data) {
      if (busy) return null;
      busy=true;el("save").disabled=true;var gen=generation;
      try {
        var result=await conv.service(route,data);
        if (gen!==generation || result.stale) return null;
        if (!result.ok) { el("output").textContent="Connexion non confirmée : "+result.code+". Aucun mot de passe n’a été ajouté au dialogue.";return null; }
        return result.json;
      } finally { busy=false; el("save").disabled=false; }
    }
    el("provider").addEventListener("change",provider);
    el("form").addEventListener("submit",async function (event) {
      event.preventDefault();
      var loc=root.location;
      if (loc && loc.protocol!=="https:" && !["127.0.0.1","localhost","[::1]"].includes(loc.hostname)) {
        el("output").textContent="Ouvre les réglages dans l’application locale ou via HTTPS pour saisir les identifiants.";return;
      }
      var data={provider:el("provider").value,address:el("address").value.trim(),trash:el("trash").value.trim(),invoices:el("invoices").value.trim(),allow_moves:el("moves").checked};
      var ms=data.provider==="hotmail";
      if (ms) data.client_id=el("client").value.trim(); else data.secret=el("secret").value;
      el("secret").value="";
      var result=await call(ms ? "mail_oauth_begin" : "mail_configure",data);data.secret="";
      if (!result) return;
      if (ms) {
        session=result.session;el("oauth").textContent="";
        var link=doc.createElement("a");link.href=result.url;link.target="_blank";link.rel="noopener noreferrer";link.textContent="Ouvrir Microsoft pour autoriser Eidolon";
        el("oauth").appendChild(link);el("oauth").appendChild(doc.createTextNode(" — code : "+result.user_code));el("poll").hidden=false;
        el("output").textContent="Après autorisation chez Microsoft, clique sur Vérifier l’autorisation.";
      } else el("output").textContent="Identifiants enregistrés. Demande « relève mes mails » pour vérifier la connexion et obtenir un premier bilan.";
    });
    el("poll").addEventListener("click",async function () {
      if (!session) return;
      var r=await call("mail_oauth_poll",{session:session});if (!r) return;
      el("output").textContent=r.status==="PENDING" ? "Autorisation encore en attente. Réessaie dans quelques secondes." : r.status==="CREDENTIALS_SAVED_CONNECTION_NOT_PROBED" ? "Autorisation enregistrée. Demande « relève mes mails » pour vérifier la connexion." : "Autorisation non obtenue : "+r.status;
      if (r.status!=="PENDING") {session=null;el("poll").hidden=true;el("oauth").textContent="";}
    });
    el("refresh").addEventListener("click",async function () {
      var r=await call("mail_status",{});if (!r) return;
      el("account").textContent="";
      r.accounts.forEach(function(a){var opt=doc.createElement("option");opt.value=a.id;opt.textContent=a.address;el("account").appendChild(opt);});
      el("output").textContent=r.accounts.length ? r.accounts.map(function(a){return a.address+" — "+a.provider+" — déplacements "+(a.allow_moves?"autorisés":"désactivés")+" — connexion à vérifier par un relevé";}).join("\n") : "Aucun compte configuré.";
    });
    el("folders").addEventListener("click",async function(){
      if(!el("account").value){el("output").textContent="Affiche d’abord les comptes configurés puis sélectionne le compte.";return;}
      var r=await call("mail_folders",{account:el("account").value});if(!r)return;
      el("output").textContent="Connexion vérifiée. Dossiers IMAP :\n"+r.folders.join("\n")+"\nRecopie les noms exacts de la corbeille et du dossier factures dans le formulaire avant d’autoriser les déplacements.";
    });
    provider();
    return {update:function(st){var active=st.phase==="open";panel.hidden=!active;if(!active)clear();},beforeClose:clear};
  }
  root.EidolonMailPanel={mount:mount};
  if (typeof module!=="undefined") module.exports={mount:mount};
}(typeof globalThis!=="undefined"?globalThis:this));
