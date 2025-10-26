// simple frontend search that calls /api/search?q=
let searchInput = document.querySelector('.search-form input');
if (searchInput){
  searchInput.addEventListener('input', function(e){
    const q = e.target.value.trim();
    if (!q) return; // don't spam
    fetch('/api/search?q=' + encodeURIComponent(q)).then(r=>r.json()).then(data=>{
      // naive suggestion - console log for now
      console.log('suggestions', data.slice(0,5));
    }).catch(err=>console.log(err));
  });
}
