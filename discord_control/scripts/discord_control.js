function open_call_participants(){
    console.log("open_call_participants")

    let url = "/discord_control/call_participants";

    fetch(url).then(response => response.json())
    .then(data => {
        console.log(data.data)
        updateGrid(data.data)
    })
}
