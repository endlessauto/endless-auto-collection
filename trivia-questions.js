export const QUESTION_SECONDS = 20;

// Photos are zoomed crops from Wikimedia Commons (CC licenses). Keep the credit with each photo.
const ALL = [
  { prompt: "Name this car from the back.", image: "/images/trivia/q01.webp", credit: "Berthold Werner, CC BY-SA 4.0, cropped", options: ["Lotus Esprit", "DeLorean DMC-12", "Pontiac Fiero", "Fiat X1/9"], answer: 1 },
  { prompt: "Which one is NOT a real car?", image: null, options: ["Mazda Bongo", "Honda Wiggler", "Nissan Cedric", "Subaru Sambar"], answer: 1 },
  { prompt: "Name this car from the side.", image: "/images/trivia/q03.webp", credit: "Guywelch2000, CC BY 4.0, cropped", options: ["Lamborghini Jalpa", "Ferrari 308 GTB", "Lamborghini Countach", "Ferrari Testarossa"], answer: 3 },
  { prompt: "A very controversial taillight. Name the car.", image: "/images/trivia/q04.webp", credit: "Cutlass, CC0, cropped", options: ["Chrysler PT Cruiser", "Nissan Juke", "Pontiac Aztek", "Suzuki X-90"], answer: 2 },
  { prompt: "Mitsubishi sells the Pajero as the Montero in Spanish-speaking markets. Why?", image: null, options: ["Pajero is rude slang in Spanish", "The name was already trademarked", "Montero tested better in India", "Pajero means slow in Spanish"], answer: 0 },
  { prompt: "Two sets of headlights. Name this car.", image: "/images/trivia/q06.webp", credit: "Rudolf Stricker, CC BY-SA 3.0, cropped", options: ["Fiat Multipla", "Citroën C3 Picasso", "Renault Avantime", "Fiat Panda"], answer: 0 },
  { prompt: "Check the door and the fender vents. Name this car.", image: "/images/trivia/q07.webp", credit: "Sicnag, CC BY 2.0, cropped", options: ["Mazda RX-7", "Nissan 350Z", "Mazda RX-8", "Mitsubishi Eclipse"], answer: 2 },
  { prompt: "How do you say Porsche correctly?", image: null, options: ["Porsh, one syllable", "POR-shuh, two syllables", "Por-sheh-ay", "Pors-ch"], answer: 1 },
  { prompt: "Where did the door go? Name this car.", image: "/images/trivia/q09.webp", credit: "Mr.choppers, CC BY-SA 4.0, cropped", options: ["Porsche 914", "BMW Z1", "Mazda MX-5 NA", "Lotus Elan"], answer: 1 },
  { prompt: "What is the first thing someone says at every car meet?", image: null, options: ["Is that stock?", "Nice weather today", "Can I pet your car?", "What is the gas mileage?"], answer: 0 },
  { prompt: "Which movie is this car from?", image: "/images/trivia/q11.webp", credit: "Robin Corps, CC BY-SA 2.0, cropped", options: ["Need for Speed", "The Fast and the Furious", "Gone in 60 Seconds", "Torque"], answer: 1 },
  { prompt: "Which movie is this car from?", image: "/images/trivia/q12.webp", credit: "Sicnag, CC BY 2.0, cropped", options: ["Need for Speed", "Fast Five", "Transformers", "Wanted"], answer: 2 },
  { prompt: "Which movie is this car from?", image: "/images/trivia/q13.webp", credit: "MrWalkr, CC BY-SA 4.0, cropped", options: ["2 Fast 2 Furious", "Furious 7", "Fast Five", "The Fast and the Furious: Tokyo Drift"], answer: 3 },
  { prompt: "Which movie is this car from?", image: "/images/trivia/q14.webp", credit: "TaurusEmerald, CC BY-SA 4.0, cropped", options: ["Gone in 60 Seconds", "Bullitt", "Drive", "Baby Driver"], answer: 0 },
  { prompt: "Which movie is this car from?", image: "/images/trivia/q15.webp", credit: "Thomas doerfer, CC BY 3.0, cropped", options: ["The Transporter", "Iron Man", "Wanted", "Live Free or Die Hard"], answer: 1 },
  { prompt: "Which movie is this car from?", image: "/images/trivia/q16.webp", credit: "Greg Gjerdingen, CC BY 2.0, cropped", options: ["Planes", "Cars", "Wall-E", "Bolt"], answer: 1 },
  { prompt: "Which movie is this car from?", image: "/images/trivia/q17.webp", credit: "ThijsDeschildre, CC BY-SA 3.0, cropped", options: ["Initial D", "Redline", "Speed Racer", "Gran Turismo"], answer: 0 },
  { prompt: "Which movie is this car from?", image: "/images/trivia/q18.webp", credit: "Hugh Llewelyn, CC BY-SA 2.0, cropped", options: ["Ronin", "Casino Royale", "Gone in 60 Seconds", "The Italian Job"], answer: 3 },
  { prompt: "Which movie is this car from?", image: "/images/trivia/q19.webp", credit: "Brian Leadingham, CC BY 2.0, cropped", options: ["Cars", "Herbie: Fully Loaded", "Bumblebee", "Chitty Chitty Bang Bang"], answer: 1 },
  { prompt: "Which movie is this car from?", image: "/images/trivia/q20.webp", credit: "Ank Kumar, CC BY-SA 4.0, cropped", options: ["Days of Thunder", "Rush", "Driven", "Ford v Ferrari"], answer: 3 },
];

const LOGOS = [
  { prompt: "Which car brand wears this badge?", image: "/images/trivia/logo01.webp", credit: "artistmac, CC BY-SA 2.0, cropped", options: ["Ford", "Chevrolet", "Dodge", "Buick"], answer: 1 },
  { prompt: "Which car brand wears this badge?", image: "/images/trivia/logo02.webp", credit: "MikesPhotos, CC0, cropped", options: ["Audi", "Mercedes-Benz", "Volvo", "Peugeot"], answer: 1 },
  { prompt: "Which car brand wears this badge?", image: "/images/trivia/logo03.webp", credit: "Yahya S., CC BY 2.0, cropped", options: ["Porsche", "Lamborghini", "Ferrari", "Maserati"], answer: 2 },
  { prompt: "Which car brand wears this badge?", image: "/images/trivia/logo04.webp", credit: "AlfvanBeem, CC0, cropped", options: ["Porsche", "Ferrari", "Lamborghini", "Audi"], answer: 0 },
  { prompt: "Which car brand wears this badge?", image: "/images/trivia/logo05.webp", credit: "Kenyirotsuru, CC BY-SA 4.0, cropped", options: ["Ferrari", "Dodge", "Porsche", "Lamborghini"], answer: 3 },
  { prompt: "Which car brand wears this badge?", image: "/images/trivia/logo06.webp", credit: "Tokumeigakarinoaoshima, CC0, cropped", options: ["Mazda", "Mitsubishi", "Toyota", "Hyundai"], answer: 0 },
  { prompt: "Which car brand wears this badge?", image: "/images/trivia/logo07.webp", credit: "Oleg Yunakov, CC BY-SA 4.0, cropped", options: ["Mitsubishi", "Nissan", "Honda", "Subaru"], answer: 3 },
  { prompt: "Which car brand wears this badge?", image: "/images/trivia/logo08.webp", credit: "Andrew Bone, CC BY 2.0, cropped", options: ["Peugeot", "Jaguar", "Cadillac", "Lotus"], answer: 1 },
  { prompt: "Which car brand wears this badge?", image: "/images/trivia/logo09.webp", credit: "János Tamás, CC BY 2.0, cropped", options: ["Aston Martin", "Rolls-Royce", "Bentley", "Jaguar"], answer: 2 },
  { prompt: "Which car brand wears this badge?", image: "/images/trivia/logo10.webp", credit: "Axion23, CC BY 2.0, cropped", options: ["Aston Martin", "Alfa Romeo", "Maserati", "Lotus"], answer: 2 },
  { prompt: "Which car brand wears this badge?", image: "/images/trivia/logo11.webp", credit: "Alf van Beem, CC0, cropped", options: ["Dodge", "Oldsmobile", "Buick", "Plymouth"], answer: 1 },
  { prompt: "Which car brand wears this badge?", image: "/images/trivia/logo12.webp", credit: "Robert Metz, public domain, cropped", options: ["Lotus", "Morgan", "TVR", "Caterham"], answer: 0 },
  { prompt: "Which car brand wears this badge?", image: "/images/trivia/logo13.webp", credit: "Valder137, CC BY 2.0, cropped", options: ["Hudson", "Nash", "DeSoto", "Studebaker"], answer: 3 },
  { prompt: "Which car brand wears this badge?", image: "/images/trivia/logo14.webp", credit: "Joe Mabel, CC BY-SA 4.0, cropped", options: ["Duesenberg", "Cord", "Packard", "Auburn"], answer: 2 },
  { prompt: "Which car brand wears this badge?", image: "/images/trivia/logo15.webp", credit: "Paul VanDerWerf, CC BY 2.0, cropped", options: ["Chevrolet", "Hudson", "Mercury", "Pontiac"], answer: 3 },
];

export const SETS = {
  cars: { name: "Name that car", questions: ALL.slice(0, 10) },
  movies: { name: "Which movie is this car from?", questions: ALL.slice(10) },
  logos: { name: "Guess the logo", questions: LOGOS },
};
export const DEFAULT_SET = "cars";
