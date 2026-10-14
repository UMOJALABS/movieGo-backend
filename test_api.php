<?php
declare(strict_types=1);

function respond(array $payload): never
{
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

if ($_SERVER['REQUEST_METHOD'] === 'POST' && ($_POST['action'] ?? '') === 'proxy') {
    if (!function_exists('curl_init')) {
        http_response_code(500);
        respond(['error' => 'Enable the PHP cURL extension in php.ini.']);
    }

    $base = rtrim(trim((string) ($_POST['base_url'] ?? '')), '/');
    $path = trim((string) ($_POST['path'] ?? ''));
    $method = strtoupper(trim((string) ($_POST['method'] ?? 'GET')));
    $token = trim((string) ($_POST['token'] ?? ''));
    $body = (string) ($_POST['body'] ?? '');

    if (!filter_var($base, FILTER_VALIDATE_URL) || !preg_match('#^https?://#i', $base)) {
        http_response_code(422);
        respond(['error' => 'Invalid API base URL.']);
    }
    if (!in_array($method, ['GET', 'POST', 'PUT', 'PATCH', 'DELETE'], true)) {
        http_response_code(422);
        respond(['error' => 'Unsupported HTTP method.']);
    }
    if ($path === '' || preg_match('#^https?://#i', $path)) {
        http_response_code(422);
        respond(['error' => 'Enter a relative API path, for example accounts/token/.']);
    }
    if ($body !== '') {
        json_decode($body);
        if (json_last_error() !== JSON_ERROR_NONE) {
            http_response_code(422);
            respond(['error' => 'Request body is not valid JSON: ' . json_last_error_msg()]);
        }
    }

    $headers = ['Accept: application/json'];
    if ($body !== '') {
        $headers[] = 'Content-Type: application/json';
    }
    if ($token !== '') {
        $headers[] = 'Authorization: Bearer ' . $token;
    }
    $url = $base . '/' . ltrim($path, '/');
    $curl = curl_init($url);
    curl_setopt_array($curl, [
        CURLOPT_CUSTOMREQUEST => $method,
        CURLOPT_HTTPHEADER => $headers,
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_TIMEOUT => 45,
        CURLOPT_CONNECTTIMEOUT => 10,
    ]);
    if ($body !== '' && !in_array($method, ['GET', 'DELETE'], true)) {
        curl_setopt($curl, CURLOPT_POSTFIELDS, $body);
    }
    $responseBody = curl_exec($curl);
    $error = curl_error($curl);
    $status = (int) curl_getinfo($curl, CURLINFO_RESPONSE_CODE);
    curl_close($curl);
    if ($responseBody === false) {
        http_response_code(502);
        respond(['error' => 'Could not reach the API: ' . $error]);
    }

    $decoded = json_decode($responseBody, true);
    respond([
        'status' => $status,
        'data' => json_last_error() === JSON_ERROR_NONE ? $decoded : $responseBody,
    ]);
}
?>
<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>MovieGo - Test API</title>
  <style>
    :root{color-scheme:dark;--bg:#10141d;--panel:#18202d;--line:#303c50;--text:#e7edf6;--muted:#9aa9bd;--accent:#67e8b2;--danger:#fb7185}
    *{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:14px system-ui,sans-serif}
    .wrap{max-width:1400px;margin:auto;padding:24px}h1{margin:0 0 5px;font-size:25px}p{color:var(--muted);margin:0 0 22px}
    .grid{display:grid;grid-template-columns:300px 1fr;gap:18px}.panel{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px}
    label{display:block;font-weight:650;margin:0 0 7px}input,select,textarea,button{font:inherit;color:var(--text);border-radius:7px;border:1px solid var(--line);background:#0e1520}
    input,select,textarea{width:100%;padding:9px;margin-bottom:14px}textarea{min-height:210px;resize:vertical;font:13px ui-monospace,Consolas,monospace}
    button{cursor:pointer;padding:10px 13px;font-weight:700;background:#1d7a59;border-color:#32b783}button:hover{filter:brightness(1.12)}button.secondary{background:#202a3a;border-color:#40506b}
    .row{display:grid;grid-template-columns:130px 1fr;gap:12px}#response{min-height:280px;white-space:pre-wrap;overflow:auto;background:#0a1018;border:1px solid var(--line);border-radius:8px;padding:13px;font:13px ui-monospace,Consolas,monospace}
    .status{font-weight:800;margin:0 0 10px}.ok{color:var(--accent)}.bad{color:var(--danger)}small{color:var(--muted)}
    @media(max-width:800px){.grid{grid-template-columns:1fr}.row{grid-template-columns:1fr}}
  </style>
</head>
<body><main class="wrap">
  <h1>MovieGo - testeur API</h1>
  <p>Client local de type Postman. Le serveur Django doit tourner. Les identifiants des exemples sont a remplacer par ceux de votre base.</p>
  <div class="grid">
    <aside class="panel">
      <label for="preset">Route MovieGo</label><select id="preset"></select>
      <small>Les routes privees utilisent un JWT Bearer. La connexion et le renouvellement enregistrent les jetons dans le stockage local de ce navigateur.</small>
    </aside>
    <section class="panel">
      <form id="apiForm">
        <label for="base_url">URL de base</label><input id="base_url" name="base_url" value="http://127.0.0.1:8000/api" required>
        <label for="token">Jeton access (JWT)</label><input id="token" name="token" placeholder="Connectez-vous pour le remplir" autocomplete="off">
        <div class="row">
          <div><label for="method">Methode</label><select id="method" name="method"><option>GET</option><option>POST</option><option>PUT</option><option>PATCH</option><option>DELETE</option></select></div>
          <div><label for="path">Chemin relatif a /api/</label><input id="path" name="path" required></div>
        </div>
        <label for="body">Corps JSON</label><textarea id="body" name="body" spellcheck="false" placeholder="Laisser vide pour une requete sans corps"></textarea>
        <button type="submit">Envoyer la requete</button> <button class="secondary" type="button" id="clearToken">Effacer les jetons</button>
      </form>
      <hr style="border-color:#303c50;margin:20px 0"><div id="status" class="status">Pret.</div>
      <pre id="response">La reponse de l'API apparaitra ici.</pre>
    </section>
  </div>
</main>
<script>
const examples = [
  ['Inscription client','POST','accounts/register/',{email:'client@example.com',password:'MotDePasse123!',first_name:'Amina',last_name:'Kabeya',phone:'+243900000000'},false],
  ['Connexion JWT','POST','accounts/token/',{email:'client@example.com',password:'MotDePasse123!'},false],
  ['Renouveler JWT','POST','accounts/token/refresh/',{refresh:'COLLER_REFRESH_TOKEN'},false],
  ['Profil courant','GET','accounts/me/',null,true],
  ['Modifier profil','PATCH','accounts/me/',{phone:'+243811111111'},true],
  ['Lister cinemas','GET','cinemas/',null,false],
  ['Detail cinema','GET','cinemas/1/',null,false],
  ['Creer cinema (gestionnaire/admin)','POST','cinemas/',{nom:'Cinema Central',description:'Cinema du centre-ville',adresse:'12 avenue du Commerce',ville:'Kinshasa',latitude:-4.325,longitude:15.322,telephone:'+243900000000',email:'contact@example.com',actif:true},true],
  ['Modifier cinema','PATCH','cinemas/1/',{actif:false},true],
  ['Supprimer cinema','DELETE','cinemas/1/',null,true],
  ['Lister salles (auth)','GET','salles/',null,true],
  ['Creer salle','POST','salles/',{cinema:1,nom:'Salle 1',capacite:120},true],
  ['Lister abonnements','GET','abonnements/',null,true],
  ['Creer abonnement','POST','abonnements/',{cinema:1,type_plan:'mensuel',prix:'25.00',statut:'actif',date_debut:'2026-10-01',date_fin:'2026-10-31'},true],
  ['Lister films','GET','films/',null,false],
  ['Recommandations de films','GET','films/recommandations/',null,true],
  ['Creer film TMDB (gestionnaire)','POST','films/',{titre:'Exemple de film',description:'Resume',duree:110,langue:'fr',classification_age:'13+',date_sortie:'2026-08-15',affiche_url:'https://example.com/affiche.jpg',tmdb_id:12345,source:'tmdb',genres:[1,3]},true],
  ['Lister genres','GET','genres/',null,false],
  ['Creer genre (admin)','POST','genres/',{nom:'Drame'},true],
  ['Lister demandes de films','GET','demandes-films/',null,true],
  ['Soumettre demande film','POST','demandes-films/',{cinema:1,titre_propose:'Film local',description_proposee:'Description',duree_proposee:95,genre_propose:'Drame',affiche_url:'https://example.com/affiche.jpg'},true],
  ['Approuver demande (admin)','POST','demandes-films/1/approuver/',{commentaire_admin:'Validee'},true],
  ['Rejeter demande (admin)','POST','demandes-films/1/rejeter/',{commentaire_admin:'Informations insuffisantes'},true],
  ['Lister seances','GET','seances/',null,false],
  ['Filtrer seances par genre et dates','GET','seances/?genre=1&date_debut=2026-10-20&date_fin=2026-10-25',null,false],
  ['Programmer seance (billetterie externe)','POST','seances/',{film:1,salle:1,date:'2026-10-20',heure_debut:'18:30:00',heure_fin:'20:20:00',prix:'8.50',mode_billetterie:'lien_externe',lien_billetterie:'https://billetterie.example.com/seance/1'},true],
  ['Programmer seance (paiement sur place)','POST','seances/',{film:1,salle:1,date:'2026-10-20',heure_debut:'21:00:00',heure_fin:'23:00:00',prix:'8.50',mode_billetterie:'reservation_sur_place'},true],
  ['Lister mes reservations','GET','reservations/',null,true],
  ['Reserver des places','POST','reservations/',{seance:1,nb_places:2},true],
  ['Annuler reservation en attente','POST','reservations/1/annuler/',null,true],
  ['Lister mes notifications','GET','notifications/',null,true],
  ['Marquer notification lue','POST','notifications/1/marquer_lue/',null,true],
  ['Enregistrer appareil FCM','POST','mes-appareils/',{token:'COLLER_JETON_FCM',plateforme:'android',nom_appareil:'Telephone de test'},true],
  ['Lister mes appareils FCM','GET','mes-appareils/',null,true],
  ['Supprimer appareil FCM','DELETE','mes-appareils/1/',null,true],
  ['Suivre cinema','POST','mes-suivis/',{cinema:1,notifications_activees:true},true],
  ['Lister mes suivis','GET','mes-suivis/',null,true],
  ['Ajouter preference genre','POST','mes-preferences-genres/',{genre:1,score:0.8},true],
  ['Lister mes preferences','GET','mes-preferences-genres/',null,true]
];
const $ = id => document.getElementById(id);
const preset = $('preset');
examples.forEach((item,index) => preset.add(new Option(item[0],String(index))));
function loadPreset(){const [name,method,path,body,auth]=examples[Number(preset.value)];$('method').value=method;$('path').value=path;$('body').value=body?JSON.stringify(body,null,2):'';$('status').textContent=auth?'Cette route necessite un compte autorise.':'Lecture publique.';}
preset.addEventListener('change',loadPreset);loadPreset();
$('token').value=localStorage.getItem('moviego_access')||'';
$('clearToken').onclick=()=>{$('token').value='';localStorage.removeItem('moviego_access');localStorage.removeItem('moviego_refresh');};
async function proxy(data){const response=await fetch(location.href,{method:'POST',body:data});return await response.json();}
function requestData(method,path,body,token){const data=new FormData();data.append('action','proxy');data.append('base_url',$('base_url').value);data.append('method',method);data.append('path',path);data.append('token',token||'');data.append('body',body||'');return data;}
$('apiForm').addEventListener('submit',async event=>{
  event.preventDefault();const status=$('status'),output=$('response');status.textContent='Requete en cours...';status.className='status';
  const method=$('method').value,path=$('path').value.trim(),body=$('body').value.trim();
  try{
    let result=await proxy(requestData(method,path,body,$('token').value.trim()));
    const pathLower=path.toLowerCase();
    if(result.status===401&&!pathLower.endsWith('accounts/token/')&&!pathLower.endsWith('accounts/token/refresh/')){
      const refresh=localStorage.getItem('moviego_refresh');
      if(refresh){const refreshed=await proxy(requestData('POST','accounts/token/refresh/',JSON.stringify({refresh}),''));if(refreshed.status>=200&&refreshed.status<300&&refreshed.data.access){$('token').value=refreshed.data.access;localStorage.setItem('moviego_access',refreshed.data.access);result=await proxy(requestData(method,path,body,refreshed.data.access));}}
    }
    const code=result.status||500;status.textContent='HTTP '+code;status.className='status '+(code>=200&&code<300?'ok':'bad');output.textContent=JSON.stringify(result.data??result,null,2);
    if(result.data&&result.data.access){$('token').value=result.data.access;localStorage.setItem('moviego_access',result.data.access);if(result.data.refresh){localStorage.setItem('moviego_refresh',result.data.refresh);}status.textContent+=' - JWT enregistre dans ce navigateur';}
  }catch(error){status.textContent='Erreur du testeur';status.className='status bad';output.textContent=String(error);}
});
</script></body></html>