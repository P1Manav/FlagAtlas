// Sample client JS with Flagsmith client checks
if (flagClient.hasFeature("dark_theme")) {
    document.body.classList.add("dark");
}
console.log("Sample client loaded", flagClient.getValue("client_welcome_banner"));
