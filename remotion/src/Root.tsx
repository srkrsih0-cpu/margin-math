import React from 'react';
import { Composition } from 'remotion';
import { VoxShort, VoxShortProps } from './VoxShort';

const defaultProps: VoxShortProps = {
  durationInFrames: 1350,
  themeIndex: 0,
  topic: "Costco $1.50 Hot Dog Unit Economics",
  hookBig: "$1.50",
  hookSmall: "SOLD SINCE 1985",
  evidenceHeadline: "Adjusted for inflation, it should cost over $4.50 today.",
  evidenceHighlight: "$4.50 today",
  evidenceSource: "EST. INFLATION MATH · 1985–2027",
  cardLeftLabel: "HOT DOG + SODA",
  cardLeftValue: "$1.50",
  cardRightLabel: "MEMBERSHIP CARD",
  cardRightValue: "$65/YR",
  chartTitle: "THE HIDDEN MATH",
  chartSubtitle: "Estimated unit economics per combo",
  chartLabels: ["Price", "Est. Cost", "Margin", "Member Fee"],
  chartValues: [1.5, 2.0, -0.5, 65.0],
  takeawayBig: "RETENTION",
  takeawaySub: "One $65 membership covers ~130 hot dog combos.",
  ctaSub: "Real numbers behind everyday businesses.",
  words: [],
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="MarginMathShort"
      component={VoxShort}
      durationInFrames={defaultProps.durationInFrames}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={defaultProps}
      calculateMetadata={({ props }) => ({
        durationInFrames: Math.max(300, Math.round(props.durationInFrames || 1350)),
      })}
    />
  );
};
