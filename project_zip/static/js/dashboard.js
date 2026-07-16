// ==========================
// WebSocket Connection
// ==========================

const socket = new WebSocket(
    "ws://127.0.0.1:9000/ws/dashboard"
);

// ==========================
// Cards
// ==========================

const totalLogs = document.getElementById("totalLogs");
const errors = document.getElementById("errors");
const warnings = document.getElementById("warnings");

// ==========================
// Activity Table
// ==========================

const activityTable = document.getElementById("activityTable");

// ==========================
// Pie Chart
// ==========================

const pieChart = new Chart(

    document.getElementById("pieChart"),

    {

        type:"pie",

        data:{

            labels:[
                "Errors",
                "Warnings",
                "Info",
                "Debug"
            ],

            datasets:[{

                data:[0,0,0,0],

                backgroundColor:[
                    "#ef4444",
                    "#facc15",
                    "#22c55e",
                    "#3b82f6"
                ]

            }]

        },

        options:{

            responsive:true,

            maintainAspectRatio:false

        }

    }

);

// ==========================
// Line Chart
// ==========================

const lineChart = new Chart(

    document.getElementById("lineChart"),

    {

        type:"line",

        data:{

            labels:[],

            datasets:[

                {

                    label:"Parser",

                    data:[],

                    borderColor:"#3b82f6",

                    fill:false

                },

                {

                    label:"Analyzer",

                    data:[],

                    borderColor:"#ef4444",

                    fill:false

                },

                {

                    label:"Recommendation",

                    data:[],

                    borderColor:"#22c55e",

                    fill:false

                },

                {

                    label:"Summary",

                    data:[],

                    borderColor:"#facc15",

                    fill:false

                }

            ]

        },

        options:{

            responsive:true,

            maintainAspectRatio:false,

            animation:false,

            scales:{

                y:{

                    beginAtZero:true

                }

            }

        }

    }

);

// ==========================
// Receive Dashboard Data
// ==========================

socket.onmessage = function(event){

    const data = JSON.parse(event.data);

    // ----------------------
    // Cards
    // ----------------------

    totalLogs.innerHTML = data.total_logs;

    errors.innerHTML = data.errors;

    warnings.innerHTML = data.warnings;

    // ----------------------
    // Pie Chart
    // ----------------------

    pieChart.data.datasets[0].data = [

        data.errors,

        data.warnings,

        data.info,

        data.debug

    ];

    pieChart.update();

    // ----------------------
    // Line Chart
    // ----------------------

    const time = new Date().toLocaleTimeString();

    lineChart.data.labels.push(time);

    lineChart.data.datasets[0].data.push(data.agents.Parser || 0);

    lineChart.data.datasets[1].data.push(data.agents.Analyzer || 0);

    lineChart.data.datasets[2].data.push(data.agents.Recommendation || 0);

    lineChart.data.datasets[3].data.push(data.agents.Summary || 0);

    // Keep last 15 values

    if(lineChart.data.labels.length > 15){

        lineChart.data.labels.shift();

        lineChart.data.datasets.forEach(dataset => {

            dataset.data.shift();

        });

    }

    lineChart.update();

    // ----------------------
    // Activity Table
    // ----------------------

    activityTable.innerHTML = "";

    data.activity.forEach(item=>{

        activityTable.innerHTML += `

        <tr>

            <td>${item.time}</td>

            <td>${item.agent}</td>

        </tr>

        `;

    });

};

// ==========================
// Connection Status
// ==========================

socket.onopen = ()=>{

    console.log("Dashboard Connected");

    setInterval(()=>{

        socket.send("ping");

    },1000);

};

socket.onclose = ()=>{

    console.log("Dashboard Disconnected");

};