// Opens one of the plugin's live folders.
function streamelements_folder(name) {
    fetch(`/streamelements/folder/${name}`)
        .then(response => response.json())
        .then(folder => updateGrid(folder.data))
        .catch(error => console.error("StreamElements folder:", error));
}
