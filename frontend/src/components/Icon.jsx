const paths = {
  shield: "M12 22s7-3 7-11V5l-7-3-7 3v6c0 8 7 11 7 11Z M9 12l2 2 4-4",
  arrow: "M4 12h15m-6-6 6 6-6 6",
  check: "m5 12 4 4L19 6",
  file: "M13 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V10Zm0 0v7h7M8 14h8m-8 3h5",
  upload: "M12 16V4m-5 5 5-5 5 5M5 15v5h14v-5",
  download: "M12 4v12m-5-5 5 5 5-5M5 15v5h14v-5",
  lock: "M6 11h12a1 1 0 0 1 1 1v8H5v-8a1 1 0 0 1 1-1Zm2 0V7a4 4 0 0 1 8 0v4m-4 4v2",
  info: "M12 10v6m0-9h.01M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0Z",
  eye: "M2 12s3-6 10-6 10 6 10 6-3 6-10 6-10-6-10-6Zm13 0a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z",
  plus: "M12 5v14M5 12h14",
  minus: "M5 12h14",
  trash: "M4 7h16m-10 4v6m4-6v6M6 7l1 13h10l1-13M9 7V4h6v3",
  camera: "M4 7h4l2-2h4l2 2h4v12H4Zm11 6a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z",
};

export default function Icon({ name }) {
  return (
    <svg className="icon" aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
      <path d={paths[name]} />
    </svg>
  );
}
