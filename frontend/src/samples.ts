export interface Sample {
  name: string
  hint: string
  text: string
}

export const SAMPLES: Sample[] = [
  {
    name: 'AI boilerplate',
    hint: 'should stamp AI',
    text:
      'It is important to note that artificial intelligence represents a transformative ' +
      'paradigm shift for stakeholders. It is worth noting that leveraging robust solutions ' +
      'seamlessly remains crucial for various sectors. Furthermore, a holistic and ' +
      'comprehensive approach underscores the multifaceted tapestry of responsible deployment. ' +
      'Moreover, fostering pivotal innovation requires stakeholders to navigate the ' +
      'complexities of this landscape. In conclusion, a testament to transformative progress ' +
      'underscores the crucial importance of comprehensive collaboration.',
  },
  {
    name: 'Ramen review',
    hint: 'should stamp human',
    text:
      'ok so i finally tried that new ramen place downtown and honestly? underwhelming. ' +
      'the broth was fine but they put WAY too much sodium in it and i was thirsty for like ' +
      "three hours after. my friend got the spicy version and said it was better. probably " +
      "won't go back unless someone drags me there. oh and parking was a nightmare... we " +
      'circled the block like four times. anyway. 6/10 would not recommend unless you REALLY ' +
      'love salt and suffering lol',
  },
  {
    name: 'Formal economics',
    hint: 'should land uncertain',
    text:
      'The relationship between monetary policy and asset price inflation has been ' +
      'extensively studied in the literature. Central banks face a fundamental tension ' +
      'between their mandate for price stability and the unintended consequences of ' +
      'prolonged low interest rates on equity and real estate valuations.',
  },
]
